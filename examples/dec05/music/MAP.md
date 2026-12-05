# Music coverage map · December 5

A desk map of everything the repository knows about the transform words (TCX20 and HQ) of the hidden roles, written by a research workflow (six readers: TCX20, HQ, field map, targets, data, evidence; a synthesis; a critique, which did not deliver its review, so the independent review is the consult memo instead) and checked against the repository where marked. Development reading only: nothing here is registered, and figures from spent data (November 27/28) are descriptive. Sealed TEST material, Session E and `contrib/kcbsdrm/reference|keys` were not read.

Companion notes: [prior art](../../../docs/prior-art-2026-12-05.md), [cross-airing identity](README.md).

## State of music decoding

MUSIC DECODING TODAY (repository HEAD, 2026-12-05).

What the receiver does. Every hidden-role TCX20 (0xFC-0xFF) and HQ (0xF8-0xFA) word is concealed. This holds in the merged per-frame scheduler (8d8870d, examples/dec04/scheduler/DESIGN.md:55-66, frame_policy.py:25-47), keyed_listen (scripts/keyed_listen.py:44-45) and listener v3. Music therefore keeps only role 0. On DEV this is exactly 25.0% of music words (dev0448 16,491/65,985; dev1246 5,240/20,959; work/devsets, development data). The a3s-fill registered run (618176a, SHIP with flags) changed role-1 fill only: role-1 TCX/HQ words are concealed instead of donor-filled (Dm 3.70 points on music). No IQ-only TCX20 or HQ hidden-byte commit has ever been applied to a real broadcast render. The only broadcast render with hidden transform words supplied is the November 27 reference-assisted FM/CD mask set (SPENT, descriptive only; docs/nov27-mask-validation.md). It gave 7 TCX-only group-positions, 105 frames, with j10 recovered by sign-bit matching.

Where music stands on the metric (A1 equivalent i.i.d. erasure from lsd_lo, examples/nov30/byte-sensitivity/steady.py; 25% = covered):
- Today's policy on synthetic music (syn-dev, development): 64% (63-66).
- Real November 27 words (spent, descriptive; computed by the targets reporter in scratch nov27_ladder.json): role 0 with all 10 groups present = 8.36 dB = 62.6%.
- The published 14.28 dB (>75%) is the same render with 2 of 10 groups unkeyed. Removing 2 groups reproduces 14.284 dB; I spot-checked this in scratch nov27_coverage.json.
- Best keyless estimator (--stable-music): 8.92 dB = 65.9%. Target: 3.516 dB.

Every prior line and what it achieved:

(1) TCX20 evidence study (Nov 30, examples/nov30/a3h/tcx20, development). There are two IQ-only evidence types:
- An exact arithmetic-coder gate (termination, lastnz, no overflow) that works as a joint gate on j4-j8. A wrong j4-j8 passes 0.040-0.094 of DEV broadcast frames without ctx-HM. A wrong j9 passes 0.60-0.72 and a wrong j10 0.998, so the gate gives no evidence on j10.
- Continuity of prefix-determined spectral lines against the exact neighbour. L2 top-1 for j5-j8 is 0.77/0.87/0.86/0.76, against 0.02-0.31 for A2's scores.

(2) A3.1-T v1 (refuted at n_gate 2-3) and v2, frozen at 3d19258. On syn-dev at n_gate>=4: 132/170 roles exact on j5-j8, 0 wrong (development, post-hoc scope). No registered accuracy evaluation was ever run.

(3) E1 (registered 39eba87, complete 3f1fdfe, 2026-12-03 09:21:55 UTC; verified in examples/dec01/a3t-v2-e1/addenda.md:25 and results/dev_summary.json).
- Verdict FAIL_M4_PASS_M7. Leaks: 29/624 at m=4, 4/572 at m=5, 0/544 at m=6, 0/514 at m=7; 6140 m=4 0/187.
- Consequences: widening is dropped, j9 is barred on broadcast (truth-(b) upper bound 5.89% > 4%), and broadcast commits stay exploratory. The next step is a leak-curve v3 tested on E3. The roadmap row at docs/iq-only-roadmap.md:222 ('E1 about half done') is stale.

(4) TCX20 roles 2-3: a design note only (150c90f), not registered. A registration costs about 63.5 CPU-h against a 36 CPU-h budget, or about 23 CPU-h with a checkpointed probe that has not been built. The front end puts the truth in its set about 0.66*q3 of the time at K=64.

(5) TCX20 j10: no evidence type. A wrong j10 gives back about 20% of the oracle TCX20 gain.

(6) Oracle value studies (syn-dev):
- TCX20 commits: median 52.6 points of gain. Whole role 1.3%. On the nov27 re-encode: 28.0% whole role, 33.1% with j10 fill, 2.8% with HQ added.
- HQ commits: 5.2-9.5 points where HQ is sparse; 38.9 points on the nov27 re-encode (56% HQ), where whole role reaches 21.2%.

(7) The group member's GSC+HQ five-stage pipeline: one group (in a spent TEST capture), locally unique except 3 fine-gain bits, no ground truth. It reaches 1.2% of groups.

(8) A3.H HQ whole-role, syn-dev:
- Round 1: Stage 2 lost the truth in 9/9 roles, because the low bands that carry continuity are decoded last.
- Round 2: the checkpointed enumeration probe is bit-exact and 35-42x faster (2^22 candidates in 5.6-6.4 s). End to end: 1 exact / 0 wrong / 19 abstain with the absolute floor, and 4 / 1 fully wrong / 15 without it. Acceptance is the blocker.

(9) HQ Stage 0 field map (Dec 3): role-1 envelope exact on 99.18% of DEV role-1 HQ words.

(10) H3, role-1 envelope-guided concealment: closed, -0.021 dB over the whole stream. Fine structure is 7.6 of the 8.6 dB per-frame error.

(11) hq-beam j0-j3 envelope beam (Dec 4):
- Synthetic: 25.1% exact, so issue #6's 90% is NOT REPRODUCED.
- DEV: 84.85%, INCONCLUSIVE.
- The G6 gate commits falsely 26-49% of the time when the truth is deleted.

(12) Keyless clear-field estimators (gain, noise fill, LTP pitch, IGF, harmonic carrier): stopped at 11.5 dB on Nov 27. Phase and magnitude oracles show they cannot reach 3.516 dB.

(13) Reference labels for music on real broadcast: none. The Dec 4 near-live window was 96-99% ACELP, and only 2 music groups fit the stream reference (examples/dec05/reflabel/README.md:206-217).

Environment. Neither the TCX20 probe, the HQ probes, enum probe, envbeam, H3, nor the syn-dev streams (work/phase1/streams) are built. Only their sources are in git. work/devsets/*.npz, work/evs_gcc_independent/EVS_dec and the EVS source are present.

## The gap

MODE MIX AND WHAT IS HIDDEN
- Census: ACELP 38.7%, TCX20 34.7%, HQ 26.5% (examples/nov30/byte-sensitivity/analyze_impulse.py:16-17; the census pooled TEST captures as a derived summary).
- Per capture: dev0448 is 83.4% music (TCX20 48.9%, HQ 34.5%); dev1246 is 51.4% music.
- Hidden music words are 75% of music, about 46% of all words. Today 0% of them are recovered.
- Per group there are 27 hidden key bytes: role 1 j5-j10, role 2 j0-j10, role 3 j0-j9. Role 3's j10 is clear.
- The 15 words of one role in a group share one key, so every solver works per role-group, and its evidence pools across the role's frames.

HIDDEN BITS PER WORD (fields reporter, scratch tcx_fields.json / hq_fields.json)

TCX20:
- Role 1, 48 bits: AC 33.5-36.1 + tail (signs, residual, LSBs) 11.9-14.6.
- Role 2, 88 bits: 14 LPC bits that do not affect the parse (checked on 2,647/2,647 frames); header 2; LTP 4.7-6.1; ctx-HM 0.7-1.0; IGF 8.6-10.1; AC 41.8-44.5; tail 11.9-14.6.
- Role 3, 80 bits: tail only 3.9-6.6.

HQ:
- Role 1, 48 bits: TCQ about 46 + fine gain about 1.8.
- Role 2, 88 bits: envelope about 30, TCQ 51-53, flags 1-1.5.
- Role 3, 80 bits: TCQ 45-47; fine gain all clear.

METRIC GAP
- Today: 62.6% on real Nov 27 words with full coverage (spent, descriptive), and 64% on syn-dev. Target 25%, about 38 points short. On Nov 27 that is 8.36 dB against 3.516 dB.

ROLE LADDER ON REAL WORDS (Nov 27 passage, 88% TCX20, spent)
- Role 0 only: 62.6.
- Add role 1: 49.4 (role 1 is worth 13.2 points).
- Roles 0-2: 27.6. Roles 0,1,3: 28.0. Roles 0,2,3: 27.3.
- All four roles: 0.
- Any three roles land just short of the line, and each added role is worth more than the last (13.2, 21.8, 27.6). All three hidden roles are needed.

COMMIT REQUIREMENT (whole role-groups recovered at random; noisy, 30 role-groups)
- About 70% of hidden role-groups exact with j10 exact, or about 80% with a j10 fill.
- 5% wrong commits add 2-4 points.
- Wrong words always cost more than concealed ones:
  - All hidden bytes random: >75%, against 62.6% concealed.
  - Wrong TCX20 bytes: about 2x the cost of concealment (22-35 EERF against 15).

BY MODE
- TCX20 alone, oracle exact on every hidden role:
  - Real Nov 27 passage: 6.8%.
  - HQ-heavy nov27 re-encode (56% HQ): 28-33%.
  - Census mix (HQ about 43% of transform words): about 29% by rough interpolation (not verified).
  So HQ is required at broadcast mix.
- HQ oracle: 4.8-7.1 points per 10 pp of HQ share. Real passage, all hidden HQ exact: 62.6 -> 56.7 (HQ is 12% there).
- A wrong TCX20 j10 on roles 1-2: +9-10 points on real words, about 40% of the 25-point budget. On DEV 3205 role 0 it equals concealing 21.1% of TCX20 frames (6.2% at 6140).

CAPABILITY AGAINST REQUIREMENT (IQ-only)

TCX20 role 1:
- Best: j5-j8 exact on 132/170 eligible syn-dev roles. The E1 adapter was descriptively 738/738 exact at m=5-7.
- Eligibility on keyed DEV groups (role 0 as proxy): 56.8%/32.6% at n_gate>=4 (3205/6140), 49.3%/25.3% at the leak-safe m>=6.
- j9 is barred and j10 has no evidence, so whole-role exact commits = 0.
- Even fully exact, role-1 TCX20 only moves real words 62.6 -> 51.1.

TCX20 roles 2-3: 0. Design only; true j5-j7 in the width-5 beam in 1 of 4 exploratory roles.

HQ role 1: 1/20 exact with the floor (syn-dev). HQ roles 2-3: 0, apart from the envelope (DEV G-both 99.1% exact at a 34.4% commit rate), which is worth about 0.2 dB.

HQ-favourable regime:
- 77.8% of DEV hidden HQ words sit in roles with >=9 LR frames, where the TCQ termination gate leaves 0-7 false survivors.
- That is about 28% of roles (513/518/512 of 1,805 groups for roles 1/2/3).
- Synthetic sets average 3.2 HQ frames per role, against 9.0 on DEV.

Net gap: from 0% to about 70-80% of hidden role-groups exact across both families and all three roles, at <=5% wrong, with real-broadcast truth to prove it. None of that truth exists today beyond role 0.

COVERAGE AXIS (separate from hidden roles)
- One missing group in 10, with every word exact, scores 39.8%. Two missing groups score 73.7%, because a concealed gap frame costs about 50 dB LSD against about 9 dB for an i.i.d. erasure.
- Live key coverage is 30-55%.
- So the memo's assumption that coverage >= 0.75 is enough (docs/next-steps-memo-2026-12-01.md:63) is optimistic. Gap handling must be defined before any end-to-end music claim.

## Field map

The 33-byte word is the whole 264-bit EVS frame. The mode octet is frame bits 0-7, and masked byte j covers bits 8+24j..15+24j.

TCX20 (13.2 kb/s SWB, no TNS, parse history-free; LIGHT = STREAM on 1,877 frames):
- j0: last_core_bs and overlap bits, the safety-net flag and 5 LPC bits.
- j1: LPC.
- j2: LTP lag low bits and gain (the top 4 lag bits are clear), ctx-HM flag, start of IGF.
- j3: IGF 76-89%, tuple count.
- j4: AC 64-84%.
- j5-j8: AC 97-100%.
- j9: AC 21-53%, signs 44-76%.
- j10: signs 30-72%, residual 14-27%, escape LSBs 1.3-55.6% depending on capture (56% dev0448, 1.3% Dec 4, 1.6% dev1246).
- The 14 masked LPC bits do not affect the spectrum parse (2,647/2,647 frames). The header bits are predictable from the previous slot's clear mode octet in 99.4-99.99% of frames.
- With no key bytes, a hidden word still gives gain (7 bits), noise fill (3), LTP flag and top 4 lag bits, and coder type.
- Escape LSBs are read backwards from bit 263.

HQ:
- Bit 7 is the class top bit; 0xF9 forces bit 8 = 0, a crib for the top bit of j0's key byte.
- j0: class LSB, cmode, LCmode, 5-bit absolute first band index.
- j1-j2: Huffman envelope.
- j3: envelope LSBs 65-85%.
- j4: TCQ 67-83%, flags, envelope tail. The envelope ends past bit 104 in about 16% of words, the flags in 33.6%.
- j5-j9: TCQ.
- j10: 6 TCQ tail bits and 2 fine-gain bits.
- The p31 byte (clear) holds BWE lag and 2 fine-gain bits.
- The TCQ block uses exactly its budget, so canonical termination is an exact gate. It ends at bit 254 in 95-97% of words.
- Bands are decoded in ascending order of allocation, so the low bands that carry continuity come last. That is why byte-wise search fails.
- The bit allocation needs the whole envelope, so any wrong envelope byte desynchronises the TCQ parse.

Role 1 already holds every side field: the TCX20 header, LPC, LTP, IGF and AC to bit 127, and the HQ envelope plus flags in 99.18% of words. Its 48 hidden bits are pure spectrum.

A1 bytes (j-index; checked in examples/nov30/byte-sensitivity/results.md:55-82):
- TCX20 is exact-or-conceal up to j8: prefix j<=7 gives 28 EERF, j<=8 gives 17, j<=9 gives 2.
- HQ is the same despite its 'i' tiers: j6-j8 still cost 27/25/19 EERF against 15 for concealment, prefix j<=8 gives 12, j<=9 gives 1.

EVS source. work/ref/evs holds both the 26443-g30 (v16.3.0) and 26443-i00 (v19.0.0) archives. Their C code is CRC-identical file for file (0 differences; I checked this session), so the version question is moot.

## Approaches

### 1. Real-broadcast truth infrastructure: role-0-as-hidden labelled sets plus reference-assisted labelling of music role-groups (development truth, not a receiver feature)

- **Mechanism.** (a) Role 0 is exact in every keyed group, so hiding its bytes gives exact truth for real broadcast transform words of every family. Hiding j5-j10 poses the role-1 problem; hiding j0-j9 or j0-j10 poses the roles 2-3 problem. The reference is the same-role frame 80 ms earlier (E1's adapter). (b) For roles 1-3, use a clean copy of the same programme: a near-live stream, a station or FM copy, or a CD or archive copy of the same performance. Align it by content to the decoded role-0 words. Enumerate the key bytes of each hidden role-group under the exact gates (TCX20 termination, HQ TCQ termination), decode the candidates and score them against the reference: per-frame LSD for j0-j8, and sign-bit agreement at coefficient-stable sign addresses for j9-j10, as on Nov 27. Frame scores pool over the 15 words that share the role key. For roles 2-3, fit j0/j1 (LPC, parse-independent) to the reference envelope, j2 to the reference pitch (4 lag bits are clear) and j3 (IGF) to the reference HF band.
- **Prior attempts.** (a) E1 used DEV role 0 for the TCX20 gate (complete, FAIL_M4_PASS_M7). No HQ or roles 2-3 analogue has been run. (b) Nov 27 (SPENT): 7 of 15 TCX-only group-positions = 105 frames, full 11-byte masks including j10. Sign bits 257/259 (FM) and 256/259 (CD), against 127/123 with a 740 ms shift. Blinded controls: 4 exact, 3 abstain. Signed waveform agreement 0.930/0.926. Dec 5 reflabel did speech LSF only, with v3 agreeing with the label on 97.8-98.6%. The Dec 4 window fits only 2 music groups.
- **Expected gain.** There is no direct listener gain, since upstream decoders cannot depend on a reference. What it unlocks: the first real-broadcast labels for TCX20/HQ roles 1-3 including j10, measured gate false-accept rates on broadcast, registered tests for every IQ-only approach below, and a realistic (arm V) value pricing. An optional reference-assisted mode in our own receiver, used whenever a near-live stream exists.
- **Data.** (a) DEV nov25-0448+0457-3205 and nov25-1246-6140 role 0: development; E1 used their TCX20 role 0, so they are not fresh for TCX20 gate claims. Dec 4 streams keyed captures (development, 617 groups, only 360 TCX20 and 467 HQ role-0 words). Dec 3 sessions 2/4 (development). (b) New DRM IQ recorded while a near-live stream carries music, found by watching the clear mode bytes (for example the 04:48 UTC hour was 83% music on Nov 25). Development unless recorded under a protocol frozen beforehand (E3).
- **First experiment.** Build a music reference labeller and validate it blind on role 0 before trusting any role-1-3 label. (i) syn-dev: label hidden roles against the source PCM after a stream-quality transcode (MP3/AAC) with a random sub-ms offset, and compare with the encoder truth. (ii) The 2 Dec 4 music groups and DEV role 0 with a matching reference: hide role 0's 11 bytes and role 1's j0-j4, label them, and compare with the text truth. Every TCX20/HQ label must also pass the exact gate on all frames of its role. In parallel, schedule streams probes at music-heavy hours.
- **Kill criterion.** Kill if the role-0 blind control has any wrong label in at least 100 labelled role-groups, or if the label rate is below 30% of role-groups that fit a reference. Kill if fewer than 100 music role-groups fit a reference after 3 recording sessions; in that case switch to approach 8 (archive references).
- **Cost.** Labeller: about 2-4 days of work, reusing reflabel, the v2 beam and gate, and the HQ enum probe. Rebuild probes and syn-dev first. Recording: 1-3 streams-probe sessions; one music hour at about 33% key coverage gives about 500 transform-only keyed groups, about 1,500 hidden role-groups.

### 2. Cross-airing byte-identity check for re-aired items (repetition as an exact self-reference)

- **Mechanism.** If the DRM plays out stored EVS bitstreams, a re-aired item's words are byte-identical. Identity can be tested without any key, because the mode byte and 21 payload bytes of every word are clear in every role. When the role phase differs between airings (counter offset mod 4), a hidden role-group in airing B whose plaintext appears as an exact word in airing A (role 0, or role 1 j0-j4) gives its key bytes. That key then decodes all 15 words of that role in B's group, all modes, with no model risk. Correction to the data report: under byte identity a copy fills, it does not merely label.
- **Prior attempts.** None at octet level. The Dec 4 probe (examples/dec04/streams/probe-2000.md:291-310,436-444) found a ~7-minute item aired twice on the DRM, at 21:18 and 22:15, 3,451.9 s apart, against 3,554.24 s on KCBS-3. That was an acoustic match only. The differing spacing shows the DRM is not a fixed-delay copy of KCBS-3, but says nothing about re-encoding.
- **Expected gain.** Probably zero: if the DRM re-encodes PCM, the sub-frame offset and encoder state make the bytes differ. A priori probability is low (not verified). If positive, it gives exact keys or labels for every re-aired item. The check is decisive and costs minutes.
- **Data.** Dec 4 6140 DRM decodes of both airings (development). The 22:15 airing is in work/reflabel/keyed edo-6140-20261204T220757Z and jl1edu-6140-20261204T220059Z. The 21:18 airing predates the keyed files (from 21:47:52), so its decode from work/data-dec04-streams has to be located (not verified).
- **First experiment.** Decode the words of both airings. For each word lag in about ±(item length ± 200 s), count the words whose 22 clear bytes match exactly. Also align the clear mode-byte sequences.
- **Kill criterion.** Kill the byte-identity variant if no lag has more than 50% of words matching on at least 20 of 22 clear bytes (chance is about 0). Keep repetition only as a reference source (approach 8).
- **Cost.** Under 1 hour once both airings are decoded.

### 3. TCX20 roles 2-3: checkpointed probe, LPC solved separately, role 3 anchored to the next role 0, then role 2

- **Mechanism.** Split the 80-88 hidden bits. (i) j0 b2-b7 and j1 (14 LPC bits) never affect the parse or the gate, so solve them last by LSF continuity, as listener v3 does for ACELP, with the LVQ range check (j0 b2 pinned in 492/791 roles). (ii) Predict header bits 8-9 from the previous slot's mode octet (99.4-99.99%). (iii) j2: 4 clear lag bits, the LTP prior (lag top-2 0.90, gain top-2 0.98) and the ctx-HM flag. (iv) j3: an IGF prior or IGF continuity. (v) j4: top-k. (vi) j5-j9: width-5 beam with the strict gate over every TCX20 frame of the role at the leak-safe m*>=6, plus the near-exact gate on ctx-HM frames. Role 3 is anchored to the exact role 0 20 ms later. Role 3's j10 is clear, so an exact commit gives the whole frame. Role 2 sits between a committed role 1 and role 3.
- **Prior attempts.** Design note examples/dec01/roles23-design/design.md (150c90f), not registered. Exploratory on spent syn-dev: role 3 against the next role 0 with oracle prefix, top-1 for j4-j8 0.55/0.75/0.83/0.78/0.65; j4 top-16 0.90. True j5-j7 in the width-5 beam in 1 of 4 roles. 27 wrong V-prefixes kept no survivor. Cost 14.5 s per V-prefix; 63.5 CPU-h per role-3 registration, about 23 with option C.
- **Expected gain.** Largest of the IQ-only TCX20 lines. On real words, roles 2-3 are needed for any pass of 25% (three roles give 27-28%, all four 0%), and their marginal value exceeds role 1's (21.8 and 27.6 points against 13.2). If roles 2-3 commit at role 1's eligible rate (about 50% of role-groups at 3205), perhaps 10-20 points on TCX-heavy music (not verified).
- **Data.** syn-dev (development; spent for v2, allowed for exploratory roles 2-3 work; must be rebuilt with examples/nov30/common/prepare_streams.py). DEV role 0 posing as role 3 (development, labels exist). Reference labels from approach 1 for any registered claim.
- **First experiment.** Build the checkpointed TCX20 probe (snapshot at bit 200 before j8, porting examples/nov30/a3h2/hq-stage2/src/hq_enum_probe.c). Validate PCM bit-identical to EVS_dec and LIGHT = STREAM. Then measure the j2-j4 front-end truth-in-set at K=64 on syn-dev role 3 and on DEV role 0 posing as role 3, with LPC excluded from the search.
- **Kill criterion.** Kill if front-end truth-in-set is below 40% at K=64 (the roadmap's own kill line), or if the cost after option C is above about 30 CPU-min per role.
- **Cost.** Probe: about 1-2 days. Front-end study: about 1 day. Registration: about 23 CPU-h.

### 4. HQ role-groups in HQ-rich roles, with joint TCX20+HQ gating in mixed roles

- **Mechanism.** Restrict to roles with at least 9 LR frames, judged from the clear mode bytes. These hold 77.8% of DEV hidden HQ words (84.4% at 3205, 62.3% at 6140). The canonical TCQ termination gate leaves 0-7 false survivors there (0 at 13-15 frames), and d2 pools shrink to 5-99 classes. Role 1: d2 Stage 2 with wider cut-offs over j5-j9 (all 7 truth losses came from the 4,096/16 caps), the gate on all frames, and pool-relative acceptance (margin over the runner-up class) in place of the absolute floor. Roles 2-3: the j0-j3 envelope beam, anchored on clear information (bands 1-5 Huffman in LCmode-1 frames, the BWE-bit count and fine-gain consistency, the 0xF9 crib), then j4-j9 as for role 1. In mixed roles (65% of HQ-bearing roles also hold TCX20; 454 of 866 DEV eligible roles are mixed), the same key bytes must also pass every TCX20 frame's strict gate, so per-frame gate bits from both families add up.
- **Prior attempts.** A3.H round 1: 0 exact / 0 wrong / 8 abstain. Given the true prefix, Stage 4 accepted 4 of 4 roles with at least 9 LR frames. Round 2: 1 exact / 0 wrong / 19 abstain with the floor, 4 / 1 fully wrong / 15 without; 3 of 4 exact without the floor at >=9 LR frames. Decoys: with the true prefix removed, 1-3 wrong accepts in 25-26 cases. hq-beam: synthetic 25.1% (NOT REPRODUCED), DEV 84.85% (INCONCLUSIVE), DEV no-gate top-1 96.4% at 10-15 frames, G6 false commits 26-49% with the truth deleted. A combined HQ+TCX20 gate was never built.
- **Expected gain.** HQ is about 43% of transform words at census mix, and it is needed to cross 25% there. Oracle value is 4.8-7.1 points per 10 pp of HQ share, so roughly 13-19 points if all hidden HQ were exact (oracle, not verified at broadcast mix). The mixed-role joint gate also raises TCX20 eligibility.
- **Data.** DEV role 0 posing as role 1 (j5-j10 hidden) and as roles 2-3. Development; DEV HQ role 0 was used in hq-stage0 and the audits, so it is not fresh. An HQ-rich synthetic set whose per-role HQ counts match DEV (to build: stock re-encodes give the wrong mode mix, 56% HQ against 19% on the same Nov 27 audio). Reference labels from approach 1.
- **First experiment.** Rebuild hq_enum_probe (examples/nov30/a3h2/hq-stage2/build.py). Run 'E1-HQ' descriptively on DEV role 0 posing as role 1, in roles with at least 9 LR frames. Measure the d2 truth hand-on rate, wrong-prefix survivor counts against frame count, and the pool-relative acceptance rule's wrong-accept rate with the truth removed. Also tabulate combined n_gate (TCX20 + HQ frames) against TCX20-only n_gate on DEV.
- **Kill criterion.** Kill if d2 hands on the truth in fewer than 60% of roles at >=9 LR frames. Kill if any wrong accept appears in truth-removed pools at >=13 LR frames under the redesigned acceptance. Drop the joint gate if it adds fewer than 5 points of eligibility.
- **Cost.** Probe rebuild under 1 day. A DEV descriptive run of about 2^22 x prefixes x roles takes a few CPU-hours at 6 s per prefix.

### 5. TCX20 j10 (and j9): pooled escape-LSB magnitude evidence, overlap-add sign continuity, j10-aware gate, erasure-aware fill

- **Mechanism.** The j10 key byte is shared by every TCX20 frame of a role-group, so weak per-frame evidence pools. (i) Where escape LSBs reach j10 (59% of 3205 role-0 TCX20 frames, about 2-3% elsewhere), a wrong j10 changes |x|, and the existing det/X magnitude scores can rank it. (ii) Sign bits: ALDO overlap-add consistency in the time domain against the exact neighbour (role 1 follows role 0 by 20 ms; role 3 precedes the next role 0). (iii) A j10-aware gate: enumerate j10 on frames whose LSB region reaches it, so j9 can be committed on broadcast. (iv) Erasure-aware fill: a decoder that knows which bits are unknown zeroes or noise-fills lines whose sign is unknown, skips residual refinement and sets unknown LSBs to mid. This cuts the cost of an unresolved j10.
- **Prior attempts.** None run. Proposed in docs/handoff-review-2026-11-30.md:158,179. The gate never pins j10 (0 of 1,404 role-groups). A wrong j10 costs 20% of the TCX20 gain at frame level (16% whole role) and +9-10 points on real words. The nov27 masks resolved j10 only with a reference (spent).
- **Expected gain.** Up to 9-10 points on real words if solved, and it lowers the commit-rate requirement from about 80% to about 70%. It also unblocks j9 on broadcast: the truth-(b) failure of 4.3% was with j10 unresolved. The erasure-aware fill's share of that gain is not verified.
- **Data.** DEV 3205 and 6140 role 0 TCX20 frames posing as role 1 with j0-j9 given (development, labels exist). syn-dev for sign tests. Nov 27 descriptive only.
- **First experiment.** On DEV role-0 role-groups, rank all 256 j10 values by summed magnitude continuity over the LSB-in-j10 frames. Report per-role-group top-1 and top-4 against a shuffled-reference control. Separately, compute an overlap-add sign score over all frames. In A1's harness, compare the erasure-aware fill with the current j10 fill on syn-dev.
- **Kill criterion.** Kill evidence (i) if per-role-group top-1 is below 0.5 on LSB-reaching role-groups. Kill evidence (ii) if its top-1 is within 2/256 of the shuffled control. Keep the erasure-aware fill only if it costs less than 2/3 of the current fill's cost.
- **Cost.** About 1-2 days; reuses the tcx20 probe and scores once rebuilt.

### 6. A3.1-T v3 for TCX20 role 1 (leak-curve eligibility)

- **Mechanism.** v2's beam over j5-j7 and gate over (j8, j9), with eligibility taken from E1's leak curve: m*>=6, or >=5 for natural non-truncated roles (27 of 29 m=4 leaks came from truncated fully-TCX20 roles). No widening. j9 only through the j10-aware gate (approach 5) or not at all. j10 filled. Optionally the near-exact ctx-HM gate and HQ frames of mixed roles count toward n_gate.
- **Prior attempts.** v2 frozen at 3d19258. E1: m=4 29/624, m=5 4/572, m=6 0/544, m=7 0/514. Descriptive adapter decisions at m=5-7: 738/738 exact j5-j8. Syn-dev at n_gate>=4: 132/170 exact, 0 wrong.
- **Expected gain.** Small alone. Role-1 TCX20 fully exact moves real words only 62.6 -> 51.1. At about 49% (3205) or 25% (6140) eligibility, with j9/j10 filled, perhaps 3-6 points (not verified). Its value is as the first broadcast commits and as the committed neighbour that role 2 (approach 3) needs.
- **Data.** DEV role 1 (development; no labels for j5-j10, so accept and abstain counts only). A registered test on E3 (new role-0 recording, protocol frozen before capture) or on approach-1 labels. Never Session E, Nov 27/28, or sealed TEST.
- **First experiment.** Draft the v3 protocol from dev_summary.json's leak curve. Run it descriptively on DEV role 1 (accept rate, gate audit) and price it in A1's harness as arm V on nov27 (descriptive): measured commit shares, abstentions, j10 fill.
- **Kill criterion.** Kill if any leak appears at m*>=6 in at least 500 fresh role-0 instances, or if the arm-V value is below 2 points.
- **Cost.** Protocol and descriptive run: about 1 day plus the probe rebuild. A registered run on E3 at the scale of E1 (2,441 instances) took about 14 h on 3 workers.

### 7. Song-library references: same-performance copies from public KCBS archives and CDs (scales approach 1)

- **Mechanism.** Identify songs in the decoded role-0 audio. Find the same performance in public daily archives (Internet Archive kcbs2.2026-11-19, 22.71 h; kcbs2.2026-11-15) or on CDs. Align by content to the role-0 exact words; no broadcast clock is needed, which corrects the data report's 'zero word-aligned seconds'. Then label hidden roles as in approach 1. KCBS re-airs recordings within a day (59 min apart on Dec 4) and across dates ('My Happy Country' appears in the Nov 27 DRM, the Nov 19 FM and daily archives, and a 1991 CD).
- **Prior attempts.** The Nov 27 FM+CD copies worked (spent). The nov19 daily-clock study located songs at about 124 ms bins but used them only as a clock. No recurrence-rate sweep has been done; the scripts named 'repeat_rate' measure pitch period, not song recurrence.
- **Expected gain.** Multiplies the amount of labelled music beyond near-live windows. Development truth only.
- **Data.** Public archives. Their status is not in the standing rules: declare them external development reference material before any use. DRM captures (development, or new).
- **First experiment.** Fingerprint the DEV music periods' role-0 audio (development) against the two archives. Report the fraction of music minutes with a same-performance match and the alignment residual.
- **Kill criterion.** Kill if fewer than 20% of DEV music minutes have a same-performance copy, or if the alignment residual is too large for sign matching to pass the role-0 blind control of approach 1.
- **Cost.** About 1 day of compute and fetching (about 650 MB of M4A).

### 8. Coverage floor: hybrid render (role 0 exact plus concealment in keyed groups, estimator in unkeyed groups and gaps)

- **Mechanism.** This does not recover hidden roles. Concealed gap frames cost about 50 dB LSD each, against about 9 dB for an estimator or i.i.d.-erased frame, so the --stable-music estimator should fill only unkeyed groups and reception gaps.
- **Prior attempts.** Not done; the scheduler explicitly deferred it (examples/dec04/scheduler/DESIGN.md:66-69). The Nov 27 computation: role 0 with full coverage scores 8.36 dB, two unkeyed groups give 14.28 dB, and the estimator alone 8.92 dB.
- **Expected gain.** Removes the gap penalty that otherwise dominates end-to-end music scores (one missing group in 10 gives 39.8% even with all words exact). Required for any end-to-end or upstream music claim at 30-55% live key coverage.
- **Data.** Dec 4 streams and DEV (development); Nov 27 descriptive only.
- **First experiment.** Render hybrid against conceal-only over keyed music with real gaps, and score inside-keyed and gap frames separately.
- **Kill criterion.** Kill if the hybrid does not beat conceal-only on gap frames.
- **Cost.** Under 1 day.

### 9. Keyless clear-field and envelope-only estimators (do not reopen)

- **Mechanism.** Read clear octets only (gain, noise fill, LTP flag and pitch, IGF controls, HQ fine gains and BWE), or supply exact HQ envelopes without the fine structure.
- **Prior attempts.** Direct-octet TCX: 11.535 dB, harmonic carrier 11.532 dB, against 3.516 dB. True magnitudes with 32-iteration Griffin-Lim: 37.75%. H3: -0.021 dB. Exact envelopes on every hidden HQ frame would close about 0.2 dB.
- **Expected gain.** Negligible toward 25%.
- **Data.** None.
- **First experiment.** None. The kill criterion has already been met.
- **Kill criterion.** Already met: oracle phase and magnitude studies show this route cannot reach 3.516 dB.
- **Cost.** None.

## Reference plan

GOAL: exact labels for hidden TCX20 and HQ bytes (role 1 j5-j10, role 2 j0-j10, role 3 j0-j9) on real broadcast, obeying the data-status rules.

TIER 0: available now (all development data, no new recording)
- What: hide role 0's bytes in keyed groups.
  - Role-1 problem: hide j5-j10.
  - Role-2/3 problem: hide j0-j10 or j0-j9.
- Truth is exact, from the text-revealed key. All families are covered.
- Sources and status:
  - DEV nov25-0448+0457-3205 and nov25-1246-6140 (work/devsets): development. E1 already used their TCX20 role 0, so they cannot carry fresh TCX20 gate claims. HQ role 0 was used in hq-stage0 and the audits.
  - Dec 4 streams keyed captures (work/reflabel/keyed): development. 617 groups, speech-heavy: 360 TCX20 and 467 HQ role-0 words.
  - Dec 3 sessions 2/4: development, as the scheduler treats them.
- Limitation: the reference geometry differs. The nearest exact frame is the same role 80 ms earlier, not an adjacent role 20 ms away. Calibrate the geometry on syn-dev, where both geometries can be measured.
- Uses: E1-HQ (approach 4), the j10 study (approach 5), and the roles 2-3 front-end study (approach 3).

TIER 1: reference-assisted labels for roles 1-3 (development)
- Recording: new streams-probe sessions in which the DRM airs music while a near-live stream carries the same programme.
- Choosing the hours: the clear mode bytes show music density live. Nov 25 04:48 UTC was 83% music; the Dec 4 22:00 UTC hour was 91% ACELP.
- The labeller (approach 1):
  - Content alignment to decoded role-0 audio.
  - Enumeration under the exact gates.
  - Per-frame LSD for j0-j8.
  - Nov 27-style sign matching for j9-j10.
- Mandatory controls before any role-1-3 label is used:
  - Blind positive control on role 0 and role 1 j0-j4 in the same windows. Require 0 wrong labels in at least 100 labelled role-groups.
  - Every TCX20/HQ label must pass the exact termination gate on all frames of its role. A wrong j4-j8 passes about 0.04-0.09 per frame, compounding over frames.
  - A shifted-reference null (Nov 27 used a 740 ms shift).
- Status of the labels: evidence, not verification, exactly as with the speech reflabel. Use them for development and for calibrating gates.

TIER 1b: further references, development
- Same-performance copies from the public KCBS archives (kcbs2.2026-11-19 and -11-15) or from CDs, aligned by content (approach 7). Their status is not in the standing rules: declare them before use.
- The cross-airing octet check (approach 2) on the Dec 4 repeated item (development). If the bytes are identical, re-aired items give exact keys.

TIER 2: registered truth (E3)
- Protocol: freeze it before capture, naming the frozen labeller version, the eligibility rules and the solver versions (v3, roles 2-3, HQ).
- Recording: new DRM IQ plus a reference over music windows. About 1 music hour gives about 1,500 hidden role-groups at about 33% key coverage.
- Two independent truth sources on the same E3 capture:
  - Role-0-as-hidden truth, which needs no reference.
  - Reference labels, produced and sealed before any IQ-only solver runs.
- Pass bar: E2/E3 require 0 wrong in at least 300 commits.
- E2 (sealed synthetic) needs new music sources whose per-role HQ counts match DEV (about 9 HQ frames per role; HQ about 43% of transform words). It must not be a stock re-encode, which misstates the mix (56% HQ against 19% on the same Nov 27 audio).

EXCLUSIONS
- Session E: reserved, never used.
- Nov 27 and Nov 28: spent. Descriptive use only; Nov 27 may serve as a descriptive sanity check that the labeller reproduces the 7 TCX-only group-positions.
- Sealed TEST captures (nov25-2242, nov26-0500/0642/1008), their keys and references under contrib/kcbsdrm/reference and keys: never read.
- syn-test music (wangjaesan-03-skylark and three librosa pieces): reserved for a music A4.
- syn-dev: development; spent for v2, exploratory for roles 2-3; must be rebuilt.
- Nov 19 duet and solo recordings: not covered by the standing rules. Ask the owner before using them.

DEFINE BEFORE ANY MUSIC CLAIM
- Equivalent erasure computed inside keyed groups, with coverage reported beside it.
- An explicit rule for gaps, since one missing group in 10 scores 39.8% even with every word exact.
- ESR-equivalent alongside LSD.

## Contradictions resolved

- E1 status. The fields report and docs/iq-only-roadmap.md:222 say E1 is 'about half done' (1,297 of 2,441). The tcx20 report says it is complete. I checked: commit 3f1fdfe 'E1 complete: verdict FAIL_M4_PASS_M7'. examples/dec01/a3t-v2-e1/addenda.md:25 records the run completed on 2026-12-03 at 09:21:55 UTC with 2,441 records. results/dev_summary.json records the decision verdict FAIL_M4_PASS_M7, j9_on_broadcast False, widening_kept False and rb 27/627 (upper bound 0.0589). The roadmap row is stale, and neither the README nor the Dec 4/5 handoffs carry the verdict.
- EVS reference version. The HQ report flags that the extracted source's readme says v16.3.0, while the Nov 30 review and the evidence report cite v19.0.0 (26443-i00). I checked: work/ref/evs holds both 26443-g30 and 26443-i00 source zips. Their per-file CRC lists are identical (0 differing lines), and both readmes say 16.3.0. The decoder code is the same, so the discrepancy is moot.
- Hidden bytes per group. The task context says roles 2-3 hide j0-j10. The tcx20 and fields reports both say role 3's j10 is clear, which matches docs/iq-only-roadmap.md:233 ('27 keystream bytes'). That gives 27 hidden bytes per group, and role 3 hides 80 bits, not 88.
- 'TCX20 alone leaves 33% on broadcast-like nov27'. The tcx20 report, roadmap:225 and next-steps-memo:19 all use this phrasing. The targets report shows the nov27-programme source is a stock re-encode with 56.3% HQ among hidden-role frames (tcx20-value README:133, which I confirmed). The broadcast's own words for the same audio are 19% HQ, and on the real passage TCX20-only exact gives 6.8%. Both sides agree that HQ is needed at census mix (HQ about 43% of transform words; interpolation gives about 29%, not verified). The label 'broadcast-like' for the re-encode is wrong: it is HQ-heavier than the broadcast.
- Keyed music versus the estimator. The tcx20 report cites Nov 27 keyed music at 14.28 dB against 8.92 dB for the estimator, implying that keyed decoding is worse. The targets report shows the 14.28 dB comes from 2 unkeyed groups. I spot-checked scratch nov27_coverage.json: role0_miss2 lsd_min 14.284 over 45 pairs. Role 0 with full coverage scores 8.36 dB (62.6%), better than the estimator. This rests on spent data and is descriptive only.
- Coverage assumption. next-steps-memo:63 assumes linear mixing, so that coverage >= 0.75 would be enough. The targets report measured that, with every word exact, one missing group in 10 already gives 39.8% (two give 73.7%), because a concealed gap frame costs about 50 dB LSD against about 9 dB for an i.i.d. erasure.
- HQ A1 tiers. The HQ report summarises 'j0 and j6-j8 indifferent, j9-j10 guess-acceptable' but also says exact j0..j8 is needed. I checked examples/nov30/byte-sensitivity/results.md:55-82. The single-byte damages for j6-j8 are 27/25/19 EERF, all above concealment's 15, and the prefix curve needs k=8 (12) to beat concealment. So 'i' does not mean safe to guess. The same table answers the fields report's question about byte numbering: the column headers are j0..j10, and the text says 'payload byte 6 (j = 2)', so 'HQ needs bytes 1-5' means j1-j5.
- Composition of TCX20 j10 and ctx-HM share. The evidence report gives j10 as 63/26/11 (signs/residual/LSB) and labels it syn-dev. The tcx20 report says that figure is pooled, with syn-dev at 3/69/28, 3205 at 56/30/14 and 6140 at 2/72/26. The fields report measures LSBs at 1.3% on Dec 4. Likewise the evidence report's '22.5% ctx-HM' is the pooled field-table figure (examples/nov30/a3h/tcx20/README.md:41), against 10-11% at 3205 and about 21% at 6140 on broadcast. The 3205 04:48 capture is atypical, so j10 strategies have to be checked per capture.
- Song-library mechanics. The data report says a copy 'labels, not fills' another airing's hidden bytes, and that archive airings about 18 h away give 'zero word-aligned seconds'. The evidence report says the airings are not sample-aligned. Two clarifications. (a) Under byte identity, one known-plaintext word gives the role's key, which decodes all 15 words of that role in the group, so it fills. (b) A same-recording copy needs no clock, because it is aligned by content to role-0 audio, as the Nov 27 FM/CD copies were. Byte identity across airings is untested and a priori unlikely if the DRM re-encodes PCM.
- Gate pass rates. Several figures are quoted for a single wrong j4-j8 without ctx-HM: 0.037 (evidence), 0.030-0.058 syn-dev-heavy (tcx20), 0.040-0.094 on DEV broadcast, and '91-96% rejected' (fields). These are consistent within capture variation. Use the DEV figures for broadcast. 'Random j9 59%' (tcx20) and 'random j9 ~40%' (evidence) agree: README:6 says 59% is j9 and j10 both random, and j9 adds about 40% on top of a random j10.
- Truth behind the real-word ladder. The targets report treats the Nov 27 programme stream (150 text-supported + 450 reference-inferred frames) as exact truth. The data report notes that this reconstruction was built with external FM/CD audio and is not independent: 4 of 7 blind controls exact, 3 abstained, waveform agreement 0.930/0.926. The ladder therefore inherits that label uncertainty, besides being one TCX-heavy passage with 30 role-groups.
- HQ share bases. The figures differ only by base. The targets report gives HQ as 39.5%/52.6% of transform words on DEV role 0. The data report's all-word mixes give about 41% (dev0448) and 52% (dev1246). The HQ report's hidden-role counts give 31.9% HQ against 40.4% TCX20, which is about 44%. All are near the census figure of about 43%.
