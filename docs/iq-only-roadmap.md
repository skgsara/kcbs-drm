# Decoding KCBS-2 DRM from raw IQ only · roadmap and week-1 decision gates (2026-11-30)

**Raw IQ already gives the service, the text and exact audio for role 0. The blocker is the 27 keystream bytes per 1.2 s group that the text never reveals.**

The first week's three registered studies answer the questions the roadmap hinged on:
- **The keystream has no shortcut.** The key sweep (C) found no weak or trivially keyed construction behind the revealed keystream bytes, so the hidden bytes cannot be derived from the counter.
- **Wrong hidden bytes cost more than missing ones.** The byte-sensitivity map (A1) shows that in music frames almost every masked byte must be exact, and that nothing short of exact bytes gets the stream below 25% equivalent frame erasure. In speech, exact early bytes alone recover most intelligibility.
- **Identifiability (A2).** *Pending; see [A2](#a2--can-the-hidden-bytes-be-singled-out).*

This page replaces the plan in the session notes. Receiver integrations stay in [roadmap.md](roadmap.md). The mask-benchmark state is in the [mask-benchmark handoff](mask-benchmark-handoff-2026-11-30.md).

## Where each layer stands

| Layer | From raw IQ today | Evidence |
|---|---|---|
| RF → MSC packets | Works. How many groups come through depends heavily on the receiver | Session M: Edogawa 6140 gave 1,234 groups; Yokohama 3205 passed the power check but barely decoded |
| Transport (counter, phase, groups) | Solved | 600/600 words on the clear test service, across a counter rollover; two receivers agree on all 10,560 directly carried bits |
| Text tail → `ks[0..15]` | Works when the text cooperates | Live, under the strict gates: about 30% of complete groups. Long archives with full carousel repeats: about 80% |
| Role-0 audio (15 of 60 frames) | Exact wherever `ks[0..15]` is known | |
| The 27 hidden bytes (`ks[16..42]`) | **The blocker** | Best frozen method (params): 0.22 top-1 per byte on synthetic hidden bytes; 0.43–0.65 on real sets, with about 0.20–0.23 on `0x5x` mode groups |
| The keystream itself | No weak construction found | [Key sweep](../examples/nov30/key-sweep/results.md): about 3.8 × 10^12 tuples, four reviewed families null |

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

*Pending: the registered scoring run is finishing. This section will give the oracle ladder (L0 everything else known, L1 operational, L2 prefix only), the joint all-27 rate, the registered decision and the A1 × A2 cross-table.*

## Revised roadmap

*To be finalised with the A2 outcome.*
