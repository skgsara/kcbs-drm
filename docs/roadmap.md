# KCBS-2 DRM roadmap — raw IQ to good audio, and upstream

**The goal.** Decode North Korea's KCBS-2 DRM service from a raw I/Q recording alone, produce good-quality
audio for every content class it carries — music (EVS TCX20 and HQ transform frames) and speech (EVS ACELP)
— and contribute the decoder to the open receiver projects so anyone can listen: Dream, DecDRM, OpenWebRX /
OpenWebRX+, KiwiSDR, and onair.

Nothing in the broadcast is decoded with a key from a receiver: the whole chain runs from the I/Q. Role-0 EVS
words (one slot in four) come out exact wherever a group's text tail is recovered; the other 27 masked bytes
per group are the research frontier. This file is the top-level plan. Depth is in two companion documents:

- [Next-session brief, 2026-12-06](next-session-2026-12-06.md) — **start here**: the prompt for a fresh session
  (goal, standing constraints, state of the M1 capture and build, the next steps in order, how to consult Mythos).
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

## M1 status and the way to the report (2026-12-06 night)

M1 is the shippable bar: music covered deliberately, safely and measured, with the registered numbers coming from
whole pre-fixed capture blocks that are analysed only after the analysis pieces are frozen
([plan](M1-capture-plan-2026-12-05.md), [protocol](M1-protocol-2026-12-05.md),
[amendments](M1-amendments-2026-12-06.md), [owner decisions](M1-owner-decisions-2026-12-06.md)).

| step | status |
|---|---|
| Protocol, capture plan, three analysis specs (ANALYSIS, ROLE1-TRUTH, LISTEN-SESSION) | protocol frozen; the three specs are WIP, to be frozen by one commit (numbered spec issues are collected in the review records) |
| Scout (4 rounds, 40 minutes, development data) | **done**: round 3 (08:30 UTC) and round 2 (20:40 UTC) open on 6140 kHz, rounds 1 and 4 (18:00 and 15:45 UTC) closed; placement notes in `examples/dec05/m1-capture/results/` |
| Registered block 1, 2026-12-06 08:55 to 14:55 UTC | **recorded** (JL1EDU about 89 to 90 %, Edogawa about 86.5 % of the planned time); raw IQ on branch `data-dec06-m1-block1`; not decoded |
| Registered block 2, 2026-12-06 20:45 to 23:55 UTC (placed by the time-of-day reading of the scout rule, owner decision) | **recorded** (JL1EDU 98.8 to 98.9 %, Edogawa 97.8 to 97.9 % of the 11,400 s); raw IQ on branch `data-dec06-m1-block2`; not decoded; record in `examples/dec05/m1-capture/results/session/block-20261206T204500Z-record.md` |
| Registered block 3, 2026-12-07 08:55 to 14:55 UTC (owner decision "Both") | planned; needed because under owner decision A2 blocks 1 and 2 are one session (same UTC date) and condition 5 needs two |
| Stage 2: analysis pieces | accepted by independent re-verification and committed: steps 1 to 3 (clock, arrival, merge, context, keys, `receiver_m8.py`), 4a (taxonomy, three numbers, coverage rows), 4b (drift log, checks C1 to C13), 6 (`role1_audit.py`), 7 (orchestrator pieces X1a to X1c). 4c (replay glue, Dec-4 dry run) and 8a (LISTEN generator, phase select) were accepted the same evening. Not started: 5a (driver `analyze_block.py`, `report.json`, refusals), 5b (session manifest, aggregation), the rest of step 8 (render, kit, score) |
| Freeze commit | after the build: settle the numbered spec issues as text changes, pin script, then Amendment 1 (gate values) before any registered render |
| Pilot (about 10 minutes of the owner's time, development material) | not yet |
| Stage 3: analysis of the registered blocks, role-1 audit, listening session (owner), report | not before the freeze; 3 h wall limit per block analysis, at least 6 GB free |

Open decisions that are the owner's: the shared-core licence and relicensing question (see the upstream section), the
sign-off of the freeze commit, and any capture block beyond the three above. Under owner decision A2 a session is the UTC date of a
block start, so blocks 1 and 2 (both 2026-12-06) are one session and block 3 (2026-12-07) is the second; the programme rule needs at
least three music programmes in at least two sessions, counted per frequency, and the plan does not allow extending a registered
block afterwards.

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

> **M1 protocol FROZEN + blind re-listen (owner sign-off, 2026-12-05).** The M1 protocol is frozen:
> [`M1-protocol-2026-12-05.md`](M1-protocol-2026-12-05.md) (owner signed off 2026-12-05). The registered
> capture is under way: the scout is finished, blocks 1 and 2 were recorded on 2026-12-06 and block 3 follows on 2026-12-07;
> nothing registered has been decoded or listened to. It fixes M1 as a **live receiver at a 3-5 s playout
> latency**, reports coverage as three numbers
> per class (received, keyed|received, committed|keyed), and -- because the owner's blind re-listen showed both
> metrics rank the fallback arms opposite to the ear -- makes conditions 2-3 **listening checks** for fallback
> arms (hidden reference + floor anchor in every listen, tie = pass, fine differences out of scope). The blind
> re-listen ([`RELISTEN.md`](../examples/dec05/music/listen/RELISTEN.md)) also found the deployable committer
> gives **no reliable audible benefit over conceal**, so it stays off by default. **The
> two-receiver merge is built** (item 5); next are the rest of the analysis pieces, the freeze commit, a pilot,
> then the analysis of the registered blocks ([status below](#m1-status-and-the-way-to-the-report-2026-12-06-night)).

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

Music must be covered (bar M1) before the music path goes upstream; the codec-free, key-free parts
(recognition, export, salvage, role-0 text) can go sooner. The architecture is **one shared decoder, thin
per-host adapters**, handing over at the raw 728-byte MSC frame, with EVS always built by the user (its
reference code has no redistribution licence). Recommended order and the per-host licence, reach and
acceptance analysis are in the [upstream desk study](upstream-hosts-2026-12-05.md); the summary:

1. **Shared core + `kcbsd`** in this repository first (no upstream change): `libkcbs-core` (transport, salvage,
   merge, group/word extraction, G.192/MIME) and `libkcbs-keys` (text-tail solver), plus a source-agnostic
   live receiver that merges any number of receivers at packet level and feeds a user-built EVS stage.
2. **KiwiSDR** — recognise KCBS-2 and show a panel notice instead of dead air; fix the DPRK station-list
   entries; a `--drm-rsci` option for kiwiclient. Largest reach near Korea. [jks-prv/KiwiSDR](https://github.com/jks-prv/KiwiSDR)
3. **DecDRM** — codec-free group assembly, key solver, Korean text, status and G.192 export in-tree; an EVS
   loader only if the maintainer agrees. [CasualArclamp/DecDRM](https://github.com/CasualArclamp/DecDRM)
4. **Dream** — a generic data-unit/stream export and offline finite-file input upstream, then an out-of-tree
   KCBS plug-in (the shared core plus the user's EVS). Dream is also the demodulator the others embed.
   [Drm-tools/dream](https://github.com/Drm-tools/dream) (the GitHub repository now exists;
   [SourceForge](https://sourceforge.net/projects/drm/))
5. **OpenWebRX+ / OpenWebRX** — a new `kcbs` mode modelled on TETRA, with an external user-installed
   `kcbs-receiver` binary and an optional once-per-frequency background service.
   [luarvique/openwebrx](https://github.com/luarvique/openwebrx), [jketterl/openwebrx](https://github.com/jketterl/openwebrx)
6. **onair** — listed by the project owner as a target; it needs the same desk study the four hosts above
   received (integration point, licence fit, reach, maintainer) before an integration is designed.
7. **SDRangel** — optional fifth host: a `modemdrm` KCBS component with an optional `find_package` for the
   shared core and a user EVS build.

For every host, report the service ID, text-checksum results, and the number of EVS frames supplied to the
audio decoder. The November examples provide reference packets, frame counts and audio for comparison.
[Reference decodes](november-2026.md)

Open decisions for the owner (full list in the [desk study](upstream-hosts-2026-12-05.md#open-questions-for-user)):
the shared-core licence (GPL-2.0-or-later vs the repo's GPL-3.0-only, and which authors must consent); whether
the first PRs are codec-free and key-free; and when maintainers may be contacted (the desk study made no
contact and opened no issue).
