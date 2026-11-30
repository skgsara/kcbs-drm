# Decoding KCBS-2 DRM from raw IQ only · roadmap and week-1 decision gates (2026-11-30)

**Raw IQ already gives the service, the text and exact audio for role 0. The blocker is the 27 keystream bytes per 1.2 s group that the text never reveals.**

The first week's three registered studies answer the questions the roadmap hinged on:
- **The keystream has no shortcut.** The key sweep (C) found no weak or trivially keyed construction behind the revealed keystream bytes, so the hidden bytes cannot be derived from the counter.
- **Wrong hidden bytes cost more than missing ones.** The byte-sensitivity map (A1) shows that in music frames almost every masked byte must be exact, and that nothing short of exact bytes gets the stream below 25% equivalent frame erasure. In speech, exact early bytes alone recover most intelligibility.
- **Whole groups cannot be singled out byte by byte (A2).** No evidence type put all 27 hidden bytes of a group at rank 1, in any of 22 groups, even with every other byte of the stream known. Single bytes often can be: TCX20's first four bytes operationally, and the rest only when the role's later bytes are known. The registered outcome retires the per-group bit-exact milestone.

This page replaces the plan in the session notes. Receiver integrations stay in [roadmap.md](roadmap.md). The mask-benchmark state is in the [mask-benchmark handoff](mask-benchmark-handoff-2026-11-30.md).

## Where each layer stands

| Layer | From raw IQ today | Evidence |
|---|---|---|
| RF → MSC packets | Works. How many groups come through depends heavily on the receiver | Session M: Edogawa 6140 gave 1,234 groups; Yokohama 3205 passed the power check but barely decoded |
| Transport (counter, phase, groups) | Solved | 600/600 words on the clear test service, across a counter rollover; two receivers agree on all 10,560 directly carried bits |
| Text tail → `ks[0..15]` | Works when the text cooperates | Live, under the strict gates: about 30% of complete groups. Long archives with full carousel repeats: about 80% |
| Role-0 audio (15 of 60 frames) | Exact wherever `ks[0..15]` is known | |
| The 27 hidden bytes (`ks[16..42]`) | **The blocker** | Best frozen method (params): 0.22 top-1 per byte on synthetic hidden bytes; 0.43–0.65 on real sets, with about 0.20–0.23 on `0x5x` mode groups |
| The keystream itself | No weak construction found so far | [Key sweep](../examples/nov30/key-sweep/results.md): 3.76 × 10^12 tuples tested in four reviewed families, all null; two scans still running |

## Week-1 decision gates

### C · Is the keystream a weak construction?

**No hit.**
- 3GPP ciphers, 42 block-cipher configurations, hashes, HMAC and RC4 were tried under dictionary and counter-derived keys.
- So were AES-128 under every 32-bit key in nine encodings, MT19937 and 48-bit LCG streams, and time seeds wider than 32 bits.
- None reproduces `ks[0..15]` on the 865 exact-label March keys.
- Every family passed known-answer tests, found planted keys and was reviewed independently.

Two scans are still running and will be added to the report:
- the 2^32 seed scan over 18 library generators;
- the SM4 half of the 32-bit-key search.

**Decision.** Treat the keystream as a sound cipher. The only routes to the hidden bytes are codec redundancy (A2, A3) and, outside this project's scope, a key from an authorised receiver.

The details are in [the key-sweep results](../examples/nov30/key-sweep/results.md).

### A1 · How much does a wrong hidden byte hurt?

**Impulse map (one corrupted role in a clean history):**
- **TCX20** (35% of broadcast frames) is exact-or-conceal up to byte 9: a near miss is worse than concealing the role.
- **HQ** (27%) needs bytes 1–5 exact.
- **ACELP speech families** (35%) hinge on payload byte 6 (j = 2). Single late bytes cost little, but jointly about six exact bytes are needed before guessing beats concealment.

**Steady state (every group in the receiver's real state):**
- Concealing the hidden roles gives 62–69% equivalent i.i.d. frame erasure, which is about today's receiver.
- No strategy without exact bytes reaches 25%.
- In speech, exact bytes j ≤ 4 of the hidden roles, with the late bytes filled from a neighbouring frame, give eSTOI 0.76 against 0.32 for concealment. In music the same gives nothing.

**Decision (registered rule).** Exact bytes are required for any perceptual milestone at these levels, so the next method must recover bytes exactly, not approximately. A receiver can still choose per frame from the clear mode byte: conceal TCX and HQ role frames it cannot resolve, and decode ACELP frames once their early bytes are right.

The details are in [the A1 results](../examples/nov30/byte-sensitivity/results.md).

### A2 · Can the hidden bytes be singled out?

**Oracle ladder.** All 256 values of one hidden byte were decoded and ranked by six scores that use no clean audio. Three levels of what else is known:
- **L0:** every other byte of the stream;
- **L1:** operational, with the other hidden roles erased;
- **L2:** only the bytes before this one in the role.

| | L0 | L1 | L2 |
|---|---|---|---|
| Hidden byte at rank 1, best single score (census-weighted) | 0.44 (combined) | 0.33 (combined) | 0.26 (params) |
| All 27 hidden bytes of a group at rank 1, any score | 0 of 22 | 0 of 22 | 0 of 22 |
| All 11 bytes of a role at rank 1, any score | 0 of 136 | 0 of 136 | 0 of 104 |

**What else it shows:**
- **Not a codec limit.** Almost no wrong value decodes to the same audio as the truth (median 0 equivalent candidates per byte). The bytes are there to find. What is missing is a way to tell the right decode from 255 wrong ones without a reference.
- **Late bytes need the later bytes.** In TCX20, bytes 4–8 are must-exact in A1 and identifiable 0.62–0.81 of the time at L1, but only 0.02–0.50 at L2. Recovering bytes one at a time in bitstream order cannot get them. Inferring a role's late bytes jointly might.
- **Confident calls are reliable.** Params' calls at a maximum probability of at least 0.98 cover 11% of the hidden bytes at L1, and all 111 were right. The same held on every benchmark set in the [mask-benchmark handoff](mask-benchmark-handoff-2026-11-30.md).

**Decision (registered rule): retire.** The per-group bit-exact (60/60) milestone is not attainable from codec redundancy with these evidence types. The rule is conditional on C staying null.

Two caveats:
- **It is a lower bound.** A joint method or a new evidence type could do better.
- **Small joint sample.** The joint figure rests on 22 groups, so rates up to 12.7% are not excluded.

The details are in [the A2 results](../examples/nov30/identifiability/results.md).

## Revised roadmap

**The milestone changes from bit-exact to perceptual.** The target becomes listenable audio, measured as A1 measured it:
- equivalent i.i.d. frame erasure;
- for speech, eSTOI.

The baseline to beat is role 0 plus concealment: 62–69% equivalent erasure, and eSTOI 0.32 in speech. Exact bytes stay the means, because A1 shows that near misses in TCX and HQ are worse than concealing.

**A3 · Confidence-gated partial decode, then whole-role inference (weeks 2–6).**
1. **A3.0, the cheap baseline (week 2).** Decode with what is already reliable, conceal the rest, and measure the steady state with A1's tools. Choose per role frame from the clear mode byte:
   - commit params' calls at ≥ 0.98;
   - commit TCX20 bytes 0–3 where params is confident;
   - decode ACELP frames once their early bytes are committed;
   - conceal TCX and HQ role frames whose must-exact bytes are not all committed.
2. **A3.1, whole-role inference for the late bytes.** Search a role's late bytes jointly across its 15 frames, scored with params-style field priors plus the acoustic evidence. The bytes in scope are TCX20 j4–j8, and the other families' must-exact bytes. This is where A2 says the information is: the same scores reach 0.6–0.8 per byte when the later bytes are known. Output per role: commit, fill or conceal, from calibrated confidence.
3. **Gate.** Neither step touches sealed data until it beats role 0 plus concealment on synthetic dev data. Then freeze and score once on the still-sealed syn-test set and a new prospective recording (A4).

**B · Text-key coverage (start week 2).** Without `ks[0..15]` a group loses role 0 too, so coverage multiplies every gain above. The aim is to close the gap between about 30% live and about 80% in archives. The means:
- a CRC-constrained record search with a language model;
- templates from the bulletin archive;
- handling of carousel period changes.

**D · AM as a reference (whenever matching AM windows exist).** A2's planted control shows that a clean reference ranks the truth first among all non-identical candidates. A reference is exactly the evidence the six scores lack. Simultaneous AM is a degraded reference of the same programme, on the same clock in one IQ stream. The next measurement:
- AM-referenced identifiability on the matched November windows;
- an automatic detector that turns the mode on only when role-0 audio matches AM.

**E · Receiver (once A3.0 shows a gain).** The pieces:
- one command from IQ to text, audio and a coverage report;
- streaming with a persistent decoder;
- soft-decision combining across receivers.

The KiwiSDR, Dream and DecDRM integrations in [roadmap.md](roadmap.md) follow.

**C · Closed unless the two running scans hit.** The SM4 half of the 32-bit-key search and the 2^32 seed scan keep running in the background. A hit would void A2's decision and skip straight to E. Otherwise the key side stops here.
