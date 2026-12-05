# LISTEN-SESSION-SPEC: blind listening session generator and scorer for the M1 "music covered" capture

Status: SPEC, stage 1, written before any registered capture data exists. To be frozen with the other M1 pieces.
Stage 2 implements it as `examples/dec05/m1-capture/listen_session.py` plus tests; this document is the contract and
the implementation may not choose anything this document fixes. Where a choice is still open it is in section 14 with a
recommendation and its cost, and the owner or Mythos settles it BEFORE the freeze commit, never after data.

It instantiates `docs/M1-capture-plan-2026-12-05.md` section 8 (listening session) and `docs/M1-protocol-2026-12-05.md`
sections 2, 3 and 6 (never worse than the simple alternatives; gaps measured; blind A/B on >= 20 music excerpts). It
changes no word of either. The aggregation rule is the one the owner agreed on 2026-12-05 (plan section 8): a programme
fails if the alternative is preferred in more excerpts than the shipped policy is, ties ignored, and every single
preference for an alternative is listed by name.

Labelling. Every number in sections 13 and 15 marked FEASIBILITY CHECK ON DEVELOPMENT DATA comes from cheap runs on
development data (March/November group sets, the public-domain dev streams, the Dec-4 merged pair). They show that the
method runs and what to expect. They are not results and may not be cited as evidence about the registered capture.
No registered data was read. No listening was done. Scratch evidence and the throwaway prototypes that produced the
numbers: `/tmp/claude-0/s/620788846405/scratchpad/listen-spec/EVIDENCE.txt` and `.../listen-spec/proto/` (`run_all.sh`
reproduces every number; the seeds in the prototypes differ from the constants fixed below, so the numbers are
method-level, not bit-level).

Pins at writing: HEAD 2a1545bc (all 21 file hashes of section 3 were re-checked unchanged at HEAD 82350b11 after other
processes had moved HEAD; the numbers of section 15 were measured at 2a1545bc on the same pinned files). The v3 re-ranker model (`work/dec03-rerank/model-v3-signed-nostatic.pkl`, sha256
33327126991e8ffa0da81bc3a7094f2444cdd1007d14461b236b11de6e467c6f) is NOT present in this tree, so the shipped policy
with the v3 gate could not be run; section 4 says what that means.

## 0. What this session decides and what it does not

The session answers one question per programme: does a listener, hearing two clips of the same 9.6 s of broadcast music
in blind pairs, prefer conceal-only or estimator-alone to what the shipped receiver plays. It is condition 2 of the
protocol (and, through the gap stretches it concentrates on, the listening half of condition 3). It is not a quality
score of the shipped receiver, not a comparison with the broadcast original (which does not exist for registered
content), and not evidence about any listener but the owner (section 12).

Not in scope and not done here: choosing the capture, the replay itself (ANALYSIS-SPEC), the committer bound, the
role-1 truth audit (ROLE1-TRUTH-SPEC), the gap-only estimator-vs-conceal development listen (GAPONLY, separate kit).

## 1. Decisions in one table

| # | Decision | Fixed value |
|---|---|---|
| D1 | Arms | S shipped (scheduler.schedule with the pinned Config, section 4), C conceal-only (S with every FILL and SOLVED slot concealed: role-0 exact words only), E estimator-alone (music estimator on the clear octets of the in-time units, nothing from the keys). G (estimator in gap stretches only) is defined but OFF (OQ2). |
| D2 | Trial format | Pair of two clips of the same excerpt, answer first / second / tie / void. 9.6 s clips (8 groups, 307,200 samples at 32 kHz, mono, 16 bit). |
| D3 | Size | N_EX = 20 excerpts; 3 to 8 per (frequency, programme); at most 6 programmes; N_EX_MIN = 12 (below it no session, "not measured"). Trials = 2 N_EX + 20 = 60, two sittings of 30. |
| D4 | Selection | Frozen rule of section 6, computed from replay output only (status, keys, units, labels); no audio and no listening enters it. Two mechanical replacements only (near-silence, panel rail), section 6.6. |
| D5 | Render | Per (frequency, programme) span, every arm decoded once with full decoder history by the stock TS 26.443 decoder, lost slots as G.192 bad frames; the excerpt is cut from the span decode. Cold-start per excerpt is not allowed (section 15, FC12). |
| D6 | Levels | No loudness normalisation anywhere. S, C, REF, S_dev, FLOOR keep the decoder's own level. E is scaled by one gain per excerpt to the active-frame RMS of S (rule L1, OQ3). |
| D7 | Reference | Hidden reference only on a development-truth panel of 10 windows from 4 public-domain dev streams (the registered broadcast has no truth). Floors are frame-loss floors: Q_R = 0.90 on the panel, Q_S = 0.80 on registered S. |
| D8 | Validity trials | VF-S 4, VI 6, VF-R 4, VR 6, plus every T-C trial whose two clips are sample-identical (null C, counted as an identical pair). Gate G1, G2, G3 and a void limit, section 11.2. A failed gate discards the session, exactly as the protocol says. |
| D9 | Aggregation | Per (programme, alternative): s = shipped preferred, a = alternative preferred, ties ignored, null pairs excluded; FAIL iff a > s. Every a is listed by name. A programme fails if it fails against either alternative. No exemption for thin programmes. |
| D10 | Blinding | Trial ids are positions in a seeded shuffle, clip names carry no arm, canonical WAV headers, equal sizes, independent TPDF dither per clip, no hash of any arm audio is committed before the sittings end. Key sealed; only its sha256 is committed before listening. |
| D11 | Determinism | One SALT derived from the frozen inputs, all randomness from seeded generators named in section 9; rebuild is byte-identical. No re-selection, no re-draw, no re-run after an answer exists (section 9.6). |
| D12 | Before freeze | A dry run on development data and an optional pilot sitting on a development kit (section 13, OQ7). |

## 2. Inputs: the replay interface as a field list

The generator reads only the replay outputs of ANALYSIS-SPEC section 6.2 plus one additive file (request R1). It never
reads IQ, never re-runs the receiver, never uses a number it computed from audio to choose anything except the two
mechanical replacements of section 6.6.

| field | file | type | used for |
|---|---|---|---|
| counter | groups_<kHz>.csv | int | group id; T(c) = 1795934381.232 + (c - 44000000) * 1.2 s only for reporting |
| window_ms, edge | groups_<kHz>.csv | int, 0/1 | window of the group; edge windows are never selected |
| status | groups_<kHz>.csv | S1..S7 | eligibility, gap and fill counts (4.2 of ANALYSIS-SPEC) |
| held | groups_<kHz>.csv | 0-7, bit p = phase p | units that exist at all |
| admitted | groups_<kHz>.csv | 0-7 | phases admitted in time (merged_in): the only units the live receiver and arm E may use |
| accepted | groups_<kHz>.csv, keys_<kHz>.npz | 0/1 | group keyed in time |
| counters, ks (N,16), accepted | keys_<kHz>.npz | arrays | keys exactly as the causal replay used them |
| window rows, programmes | labels_<kHz>.json | json | per window label and transform share; programme start_utc, minutes, windows, label |
| R1: counters (N,), du (N,3,716), held (N,3), in_time (N,3) | units_<kHz>.npz (NEW) | uint8, bool | the merged data-unit bytes the replay used (after first-copy-wins and conflict drop), so the generator never re-derives them. in_time must equal the admitted bits of the csv. |
| pins, constants | report.json | json | D = 4 s, LAMBDA = 0.5 s, C_REF, W_MS = 300000, sha256 of every output, spec sha256. The generator refuses to run if the constants differ from section 12 of this file. |
| hidden-solver outputs | hidden_<kHz>/ (joint.npz, pitch.npy, gain.npy) | npz/npy | only if the shipped Config uses the v3 gate (R2): produced by the pinned `hidden_listen_v2.py` on the adapter keyed dir, with the model sha256 recorded. |

R1 request (OQ10): add `units_<kHz>.npz` to ANALYSIS-SPEC 6.2 (about 38 MB per frequency for a 6 h night, compressed
less). Fallback if it is refused: rebuild the units from `cells/<stem>/rx/transport` with `GroupStore.from_transports`
and assert, for every counter, `held` and `admitted` equal to the csv, else stop. That duplicates replay logic and is
the less safe path.

Programmes and music windows come from `mode_mix.py` (pinned in ANALYSIS-SPEC 6.5): classes ACELP 0x50-0x9F, HQ 0xF8-0xFB,
TCX20 0xFC-0xFF, windows of 300 s, a programme = a run of at least two same-label music windows
(thresholds 0.50 / 0.60 / 2000). The generator calls `mode_mix.classify` for word classes and trusts `labels_<kHz>.json`
for programme spans; it never re-labels.

## 3. Pins

Fixed by hash at the freeze (the generator recomputes at start and refuses on mismatch). Values are as measured at HEAD
2a1545bc and are the inputs the prototypes used.

| file | sha256 |
|---|---|
| scripts/keyed_listen.py | 6572edd3eabed863379211e28a82b24bf550a7f40e6efd6e665360a22e60d6a7 |
| scripts/group_key_audit.py | 595ec3b2c2965a975f1bb3e0a1ea10c1504ab3dd9dcdb22672aafd328918c2f6 |
| examples/dec04/scheduler/scheduler.py | 337d02d4e3346e6ec7209ab3a9103dd0473799be94b5293cfc2fe186a27b9489 |
| examples/dec04/scheduler/frame_policy.py | 9e318d8ca7f0380fc6be9ef534d26feebd5df6759211d9b8321f17658188b2cb |
| examples/dec03/live-v2/hidden_listen_v2.py | d405a0032fd2a236f6b54e5451d5926486f0d5b6b54c73c38d1b4aaad018ffc3 |
| examples/dec03/live/hidden_listen.py | ec46877ec426eefc909359439f013e173b0af82866bbbd7cb825ef0285e02cfb |
| examples/dec03/syn/syn_listen.py | 351adcbd0742fb2e1b48bb52f86e7ff9576669a6a3c52d76a247d931ddded9a7 |
| examples/dec03/v4-k64/null_summary.py | a1aaa75243eeaddd9e018049c455a2e22431f6f8271aece1da3d4a6f1dc87848 |
| scripts/group_text_keys.py (frozen) | 104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e |
| scripts/group_store.py | 43d2658100adfe4e7a715f9b4253d497ffea2796f53cf16fd9625aa6f8dade55 |
| scripts/project_evs_group.py | 370777650c91ec1bfabae1a3c4ffe3b7f9e99bdb6dc172be02fc1b7f3308be9a |
| scripts/estimate_kcbs_music.py | 27e3fc660175c947c1b753beef8c0530eda46021774694c3aac3704523cdc525 |
| scripts/kcbs_music_waveform.py | e31a122b3ea463a52fb5fedcbdab13fd9f9d4bb4e1e4da614669520ef79fd19e |
| scripts/estimate_kcbs_speech.py (DIRECT column set) | 2614db994be4afafd64e06b19369f92d2612f9df63447ca01ca8a87f8be6f67a |
| models/kcbs-music-estimator-v1.npz | 5f19ee30099d7d9cc9637ed2feb30702b7b96d7d8beeb18b624e2d5c1eb8c01c |
| examples/dec05/m1-capture/mode_mix.py | 40c17714d6cf492e9ce2204812c6d1de4800692524570cb8e745c19e5adf83a3 |
| work/evs_gcc_independent/EVS_dec | 3e81f98289a5083dbacb93ffb23524519974d5a68083f31d0d823c05ede60872 |
| work/phase1/streams/eval/nov27-programme.npz | 932ac6533cecbcafd72e8ee3246fed3a1fe3f5cd8b6227b9e74c816b18f53484 |
| work/phase1/streams/eval/wangjaesan-02-seashore.npz | fb2e422cea76e439e5fea79f0954b8acb1cc3bc34d8c81d98830721719d4f12d |
| work/phase1/streams/prior/wjs-01-happy-country.npz | 1b16350767c42c486ac11162e40c7e71a56d83017c442daccee3b1191e4a2cbf |
| work/phase1/streams/prior/wjs-07-wellside.npz | 7d63330224c0cf34d70d116821e90ad9009a53c54b450ff23d5dcc3a8c840256 |
| v3 re-ranker model (only if the freeze ships the v3 gate) | 33327126991e8ffa0da81bc3a7094f2444cdd1007d14461b236b11de6e467c6f (ABSENT at HEAD 2a1545bc) |

The generator is its own module. It imports `keyed_listen` (load_transport, keyed_timeline, words, decode, is_acelp),
`group_key_audit` (write_g192), `scheduler` and `frame_policy`, `project_evs_group`, the music estimator and `mode_mix`
as pinned above. It does NOT import `examples/dec05/music/listen/gaponly_listen.py` (that file is still changing); what
the GAPONLY kit did and is reused here (canonical WAV header and fixed mtime, 64-sample edge ramp for G, a seeded
trial-independent naming scheme, V8 no rail sample) is restated in this document.

Environment: `work/venv311/bin/python`, numpy 1.26.4, scipy 1.13.1, `PYTHONHASHSEED=0`, one BLAS thread, every job under
`nice -n 10`, at most 2 heavy processes. Decoder call: `EVS_dec -q -no_delay_cmp 32 stream.192 out.raw`.

## 4. Arms

All arms are built from the same frames: the keyed timeline of the (frequency, programme) span and the in-time units.
Slots are 20 ms = 640 samples; a group is 60 slots = 38,400 samples. A lost slot is written to the G.192 stream as a bad
frame (sync word 0x6B20, length word 0, as `group_key_audit.write_g192` does); a kept slot as sync 0x6B21, length 264, 264
soft bits (0x81 / 0x7F). Concealment of a received-unkeyed group and PLC of a missing group are therefore the same
decoder act at the stream level: a lost frame. The decoder's concealment is what the receiver would do; no other
concealment is added.

Adapter keyed directory. For each (frequency, programme) span the generator writes a directory in the format
`scheduler.load_keyed` reads: `report.json` (key `transport` -> the directory below, `first_counter`), `transport/data_units.npz`
(counters, phases, du) holding ONLY the in-time units of R1, `keys.npz` (counters, ks, accepted, present) from
`keys_<kHz>.npz` with `accepted` equal to the in-time acceptance, `present` equal to `in_time`. Late units never enter:
the live receiver cannot play them and arm E may not use them. The span is
counters [c_lo(p) - 25, c_hi(p) + 5], clipped to the groups the replay has, where [c_lo, c_hi] is the programme span.

| arm | what it is | treatment of each slot |
|---|---|---|
| S shipped | `scheduler.schedule(K, Config, lsf, pitch, gain)` with the Config pinned at the freeze (gate v3, role-1 gain auto) | the shipped decision table of protocol section 1: role 0 of a keyed group EXACT; role 1 ACELP FILL (j0-j4 exact, the rest copied from the role-0 word before it, plus solved gain bits where solved); roles 2 and 3 ACELP SOLVED if the v3 gate passes; everything else, every received-unkeyed group and every missing group CONCEAL |
| C conceal-only | S with FILL and SOLVED slots turned into CONCEAL | role 0 of a keyed group EXACT; everything else lost. Same keep mask as S minus the slots whose S treatment is FILL or SOLVED. This is `keyed_timeline(..., role1='conceal')` with the roles-2/3 solved words also removed. |
| E estimator-alone | the pinned music estimator on the clear octets only | `projected_octets(du[p], ones(4, bool))` for every in-time unit, ticks = 3 * (c - c0) + p, `direct_octets` and `direct_octet_mask` into `MUS.render`; contiguous runs are rendered, gaps and missing words are silence (as in E3 arm b). No key, no exact word, no concealment is used. The estimator renders every slot of the received units, including the role-0 words S plays exactly. Rendered on the whole span and cut (partition invariance with +-5 groups of context also held, FC4, and is a build check B9). |
| G gap-only (OFF) | S outside gap stretches, E (gain-matched) inside | stretch = maximal run of consecutive groups with status S2 or S5 inside the excerpt; samples inside the stretch are S * (1 - w) + E * w, w = linear ramp (arange(64) + 1) / 65 at both inner edges, 1 between. Defined so that adding it (OQ2) is mechanical. |
| FLOOR(S) | S with extra loss | every kept slot of S is dropped independently with probability Q_S = 0.80 (generator `default_rng([20261205, 41, excerpt_index])`), then decoded as above |
| REF | the panel stream decoded with every frame good | development truth, panel only |
| S_dev | the shipped policy on a clean stream | panel stream frames with only role-0 slots kept (slot index mod 4 == 0), decoded; this is what S and C give on pure transform music when every group is keyed |
| FLOOR(R) | REF with extra loss | every slot of the panel stream dropped with probability Q_R = 0.90 (generator `default_rng([20261205, 42, panel_index])`), decoded |

Where the v3 model is absent (the state at HEAD 2a1545bc) the shipped Config cannot be built: `scheduler` needs the
hidden-solver outputs for the gate. The generator must then stop with "shipped policy not buildable" and not fall back to
gate none, because the arm would be mislabelled "shipped". The dry run uses an explicit `--proxy-policy gate-none`
(S_proxy = role 0 exact plus role-1 fill, no solved roles) and prints the word PROXY on every output. On a TCX- or
HQ-heavy programme S_proxy and the shipped S differ only in solved roles 2 and 3, which exist for ACELP words only.

C is identical to S wherever S has no FILL or SOLVED slot. On pure transform music that is everywhere: role 1 TCX20/HQ
is concealed by policy and roles 2 and 3 of transform words are concealed by policy (protocol section 1). This is a
property of the shipped policy, not a defect of the test, and it is measured: FC3. The generator detects it on audio
after the cut (the two clips are sample-identical before fade and dither) and marks the trial `null` (section 9.2); the
scorer treats it as an identical pair, never as evidence for or against C.

## 5. Hidden reference and floor anchor

Protocol section 2: every listen embeds a hidden reference and a deliberately-broken floor anchor; floor not last or
reference not near the top discards the listen. Plan section 8 turns that into pair trials: reference vs floor
(reference must win), shipped vs floor (floor must lose), reference vs shipped (reference should not lose), identical
clips (must be "can't tell").

The problem: the registered broadcast has no truth. The hidden bytes of roles 1 to 3 are not recoverable, and the
only exact audio is the role-0 words. A "reference" excerpt of registered content therefore cannot exist. Options:

| option | what | for | against |
|---|---|---|---|
| A (recommended, frozen default) | Development-truth panel: 10 windows of 8 groups from 4 public-domain dev streams (all frames known): REF = full decode; S_dev = role-0 only; FLOOR(R) = 90 % frame loss. Validity trials VF-R and VR on the panel; VF-S and VI on registered S. | exact reference, same decoder, same clip format, zero dependence on the capture | not the broadcast content; the listener may find the panel easier or harder than the registered music; validity only |
| B | A plus a broadcast truth for the registered excerpts, if one is ever obtained (a lossless or HLS reference aligned to the same counters) | reference on the real content | does not exist now; alignment and codec path unknown; cannot be a freeze dependency |
| C | No reference | none | violates protocol section 2 as written |

Panel rule (frozen, option A). Sources in this order: nov27, seashore, happy, well (the four pinned files of section 3).
For each source, candidate windows start at groups g = 5, 15, 25, ... (stride 10) with start + 8 <= number of groups in
the stream. A candidate is eligible if at least 95 % of its 480 words have mode byte >= 0xF8 (music) and at least
90 % of its 20 ms frames of REF have energy above the activity threshold (frame energy > 640 * (32768 * 10^(-60/20))^2,
i.e. above -60 dBFS rms), and none of REF, S_dev or FLOOR(R) for the window contains a rail sample (-32768 or
32767; replacement rule section 6.6). The panel takes the k-th eligible window of each source in turn (k = 0, 1, ...;
sources in order; skip a source that has no k-th window) until 10 windows. Panel index pw01..pw10 is the order taken.
Pilot panel (section 13): the same rule applied from the END of each source, sources seashore, happy, well only
(nov27 is too short), so the pilot panel and the registered panel never share a window.

Floor choice (OQ8). The floor is a frame-loss floor, not noise: it keeps the content and the decoder's own artefacts and
degrades the same way the arms degrade, so rejecting it shows the listener can rank concealment quality. Q_R = 0.90 on
REF gives, on the dev panel, about -5.8 dB level and an LSD of 22 dB against REF (FC9). Q_S = 0.80 on registered S is the
value at which FLOOR(S) has an LSD of about 24 dB against S on the dev S_proxy (FC13), the same size of spectral damage
as the panel floor; its level offset against S is about -13.5 dB, which is a loudness cue the pilot must confirm does not
make the floor trivial in a way the real arm differences are not. Alternative floors (noise at matched rms as in GAPONLY,
a low-pass anchor) are in OQ8.

## 6. Excerpt selection (frozen rule)

Constants: WG = 8 groups, MIN_SEP = 25 groups, MIN_S1 = 4, TR_MIN = 0.80, GAP_MIN = 60 words, FILL_MIN = 12 slots,
N_EX = 20, MIN_PER = 3, MAX_PER = 8, P_MAX = 6, N_EX_MIN = 12.

6.1 Units of selection. A programme is a pair (frequency, programme) taken from `labels_<kHz>.json`: every programme whose
label begins with `music-` (music-TCX-heavy, music-HQ-heavy, music-mixed; the labels of `mode_mix`). Frequencies are never pooled.
Programme counter span [c_lo, c_hi] = ceil((start_epoch - T_REF) / 1.2) + C_REF for `start_utc`, c_lo + 250 * windows - 1.

6.2 Eligible window. A start counter c0 with c_lo <= c0 and c0 + 7 <= c_hi such that, for the 8 groups c0 .. c0 + 7:

1. no group lies in an edge window;
2. every group has status S1, S2 or S5 (no S3, S4, S6, S7: an excerpt never contains a late group or a missing one);
3. at most one group is S5;
4. the first group c0 is S1;
5. at least MIN_S1 = 4 groups are S1;
6. transform share >= TR_MIN: the words of class HQ or TCX20 over all words of the in-time units in the 8 groups,
   divided by the number of those words, is at least 0.80 (the excerpt is music, not a speech stretch inside a
   programme).

6.3 Quantities computed from replay output without listening (these are the "concentrated on gap stretches where the
arms differ" quantities):

- gap_words(c0) = 60 * n_S2 + 20 * (in-time units held in S5 groups). These are received words of groups that were not
  keyed: exactly the words where S conceals and E renders, so the places where those two arms differ. Missing words
  are not counted (S PLC, E silence: both audibly empty).
- fill_slots(c0) = the number of slots in the S1 groups whose S treatment is FILL or SOLVED, computed by
  `frame_policy.decide` from the replay fields (role = slot mod 4, class from the mode byte via `mode_mix.classify`,
  keyed, received, donor present). These are the places where S and C differ. With the v3 gate absent only FILL
  exists.

6.4 Ranking. Eligible windows of a programme are sorted by the tuple
(0 if gap_words >= GAP_MIN and fill_slots >= FILL_MIN else 1, 0 if gap_words >= GAP_MIN else 1, -gap_words,
-fill_slots, c0), ascending. The list is walked in that order and a window is taken if its c0 differs by at least
MIN_SEP from every window already taken (so excerpts are at least 17 groups = 20.4 s apart). The taken windows are
the programme's selectable list L_p, in rank order, n_p = len(L_p).

6.5 Allocation.
1. Programmes with n_p >= 1 are ordered by (n_p >= MIN_PER first, minutes descending, start_utc ascending, frequency
   ascending); the first P_MAX = 6 are used, the rest are listed as unused.
2. a_p = min(n_p, MIN_PER) for each used programme (thin programme: n_p < MIN_PER, flagged `thin`, still judged by the
   same rule in section 11).
3. While sum a_p < N_EX: give one more excerpt to the programme with the smallest a_p among those with
   a_p < min(n_p, MAX_PER) (ties: the programme order of step 1); if none is left stop.
4. The excerpts of a programme are the first a_p windows of L_p. Excerpt ids e01.. are assigned by (programme order,
   c0 ascending).

Shortfall rule: if sum a_p < N_EX nothing is relaxed. With N_EX_MIN <= total < N_EX the session runs with that many
excerpts (trial count 2 * total + 20) and the report says "reduced: total < 20 excerpts required by protocol section 6";
with total < N_EX_MIN there is no session and condition 2 reads "not measured on this capture". The allocation is
printed whatever the outcome (selection report).

6.6 The two mechanical replacements (fixed now, the only places audio enters selection).
- Near silence: after rendering, an excerpt whose S clip has rms below -50 dBFS over the 8 groups is dropped and the
  next window of the same programme in L_p order that respects MIN_SEP replaces it (a pair of near-silent clips is not a
  listening test, and E fabricates energy there, FC5). If L_p has no replacement the programme keeps fewer excerpts.
- Rail: an excerpt or panel window with any sample at -32768 or 32767 in any of its clips before dither is dropped and
  replaced the same way (V8 of the GAPONLY kit).
Every replacement is written to the selection report with its reason. Nothing else may remove or swap an excerpt.

6.7 Output: `results/listen/selection.json` (committed before the kit is built): per excerpt id, frequency, programme
start_utc, c0, the 8 status letters, gap_words, fill_slots, rank, replacement reason or null; per programme n_eligible
(stride 1), n_selectable, a_p, thin flag, unused list; sha256 of every replay file read. The selection is public before
listening; it contains nothing about arms or order.

## 7. Render path

7.1 Per (frequency, programme) span:

1. Verify pins (section 3) and the replay `report.json` constants and output hashes.
2. Build the adapter keyed directory (section 4). `scheduler.load_keyed` rebuilds `keyed_timeline` and must give a stream
   whose sha256 equals the one the adapter recorded (build check B6).
3. S: `scheduler.schedule` (hidden-solver outputs from the pinned `hidden_listen_v2.py` if the Config uses v3);
   frames, keep, decision rows. C: keep_C = keep_S with every slot whose decision row is `fill` or `solved` cleared, same frames.
4. E: `MUS.render` on the projected octets of the in-time units (section 4); write into a span-length int16 array at
   word offset `(first_native_tick * 20 + first_slot - base) * 640`; zeros where no run exists.
5. FLOOR(S): per excerpt, keep_F = keep_S & (rng.random(n) >= 0.80), the generator seeded as in section 4, decoded over
   the span.
6. Decode S, C and every FLOOR(S) with `EVS_dec -q -no_delay_cmp 32` over the whole span: one decode per arm per span for
   S and C; one per excerpt for FLOOR(S) (the loss pattern is per excerpt). Output length must equal slots * 640 samples.
7. Cut each excerpt: samples [(c0 - c_first) * 38400, (c0 - c_first + 8) * 38400) of each arm's span array.
8. Null flag for T-C: C cut equals S cut sample for sample.
9. Level rule (section 8) for E. 10. Fade, dither, WAV (section 9.5).

7.2 Why full history. The decoder keeps state (concealment history, noise levels, bandwidth). A cold decoder started a
few groups before the excerpt does not reproduce what a running receiver plays: on the dev S_proxy, windows decoded from
10 groups before differ from the full-history decode in 6 of 8 windows, and in one (quiet) window the difference was as
large as the window's own energy (FC12; the cause was not investigated, concealment history is the likely one). A decode that starts at the span start and ends
at the window end is bit-identical to the full-span decode inside the window (4 of 4 windows, FC12), so the cut is
causal and reproducible. Decode cost is small: about 16 ms per group for an arm (FC2).

7.3 Build checks (all asserted at build; any failure stops the build with a message and writes nothing for the owner):

| id | check |
|---|---|
| B1 | the replay statuses of the 8 groups equal those in selection.json |
| B2 | selection is reproduced byte for byte from the replay files (two runs, same sha256) |
| B3 | every clip: 307,200 samples, mono, 32,000 Hz, 16 bit, canonical 44-byte header, 614,444 bytes |
| B4 | every WAV has the same size and the same header bytes; mtime fixed to 2026-12-05T12:00:00Z |
| B5 | no clip contains -32768 or 32767 after dither |
| B6 | the keyed stream rebuilt by the adapter hashes to the recorded value; the S decode has slots * 640 samples |
| B7 | S treatment counts per group: EXACT = 15 per S1 group, FILL + SOLVED only in S1 groups, no kept slot in S2 or S5 groups, for every excerpt |
| B8 | if fill_slots == 0 then S and C have identical keep masks and the T-C trial is null (the converse is not asserted) |
| B9 | E on the excerpt with +-5 groups of context equals E cut from the span render, for 2 excerpts chosen by the seeded generator `rng_for('b9')` |
| B10 | every trial kind count equals the formula of section 9.1; sitting sizes differ by at most 2 |
| B11 | the key hash printed at the end equals the hash of the key file on disk; no file under a tracked directory is a wav or flac |
| B12 | the kit zip has only the clips (no key, no listing of arms), stored not compressed, with fixed timestamps; entry names equal the trial ids |

## 8. Loudness and level matching

L0. No loudness normalisation to a target, no peak normalisation, no per-clip gain, anywhere, except L1. Every clip
keeps the level the decoder produced. (The GAPONLY `normalise` is for its own source files and is not used.)

L1. Arm E only, one gain per excerpt (OQ3, default ON). Active frames = the 20 ms frames of the S clip (cut, before
fade) whose energy exceeds 640 * (32768 * 10^(-60/20))^2. L_S and L_E are 10 log10 of the mean square over the samples
of those frames in S and in E. g = 10^((L_S - L_E) / 20), clipped to [0.125, 8.0]; if max |g * E| > 32000 the gain is
32000 / max |E|. E' = rint(g * E), int16, then fade and dither. The applied g, L_S and L_E go into the key and the scorer
output. Reason: the estimator is quiet by construction (dev median E-S -11.5 dB, 92 % of windows beyond 3 dB, FC5), and
an unmatched, quieter clip loses a "which is better" judgement for loudness alone, which would make the estimator half
too easy to pass. S itself is never scaled.

L2. S, C, REF, S_dev, FLOOR: no matching. S and C come from one decoder and one gain; in the dev span their active-frame
levels differ by 0.00 dB on average, 0.42 dB at most (FC5). The floors are deliberately lower in level (section 5).

L3. Listener side (sheet): set the volume once for the whole sitting and do not touch it; same playback chain for both
sittings; no equaliser. Recorded in the answer notes (section 10).

## 9. Trial list, seeds, balancing, sittings, blinding, key

9.1 Trials. N = number of excerpts (20 by default). Test trials: T-C (S vs C) and T-E (S vs E), one of each per excerpt,
2 N in all. Validity trials, fixed numbers: VF-S 4 (S vs FLOOR(S)), VI 6 (S vs S), VF-R 4 (REF vs FLOOR(R)),
VR 6 (REF vs S_dev). Total 2 N + 20 = 60. Two sittings of N + 10 = 30 trials (about 25 s per trial: two clips of 9.6 s plus the decision, so
about 13 minutes per sitting). If G is enabled (OQ2) T-G adds N more trials
(80, two sittings of 40). Null T-C trials stay in the list (they are the identical pairs of the C half) so that the list
does not depend on which pairs turn out null.

9.2 Trial record fields (key): trial id (`s<sitting>_<position>`), sitting, position, kind, excerpt id or panel id,
programme index (-1 for the panel), arm of clip 1 and of clip 2, `ref_first` (clip 1 is the a-arm), `null` (T-C only,
section 7.1 step 8), E gain, L_S, L_E, clip serials, dither seeds. The a-arm of each kind is: T-C S, T-E S, VF-S S,
VF-R REF, VR REF, VI the first of two identical copies.

9.3 Seeds and salt.
- SEED = 20261205 (clip-level streams: dither, FLOOR draws).
- SALT = first 32 hex of sha256("M1-LISTEN-V1|" + sha256(this spec file) + "|" + sha256(selection.json) + "|" + attempt),
  attempt = "1" for the first build. Nothing in it is chosen by a person at build time.
- rng_for(purpose) = numpy default_rng(int.from_bytes(sha256(SALT + "|" + purpose)[:8], "little")); purposes:
  `validity`, `sitting`, `position`, `order`, `b9`.
- dither of clip k: default_rng([SEED, 31, k]) with k = 2 * (T_before + position - 1) + (0 for clip 1, 1 for clip 2),
  T_before = the number of trials in earlier sittings (0 for sitting 1, 30 for sitting 2 at N = 20).

9.4 Construction (all by the generators above; rows are created in a fixed order: for each excerpt in id order T-C then T-E;
then VF-S in the order of perm[:4]; VI in the order of perm[4:10]; VF-R in the order of pp[:4]; VR in the order of pp[4:10]).
1. `validity`: perm = permutation(N): VF-S excerpts = perm[:4], VI excerpts = perm[4:10] (so they are disjoint, N >= 10
   guaranteed by N_EX_MIN = 12); pp = permutation(10 panel windows): VF-R = pp[:4], VR = pp[4:10].
2. Sitting of test trials (`sitting`): excerpts sorted by (programme, random draw); the type of the first test trial
   alternates T-C, T-E along that order from a random start bit; that test trial goes to sitting 1, the other to sitting 2.
   So the two test trials of an excerpt are never in the same sitting, and each sitting holds N / 2 of each type
   (within 1), programme by programme. Validity trials alternate sittings 1, 2 in row order.
3. Position (`position`): within each stratum the clip order alternates (a-arm first / second) starting from a random bit,
   strata = (kind, programme) for T-C and T-E, (kind) for the validity kinds, so each stratum is balanced to within one
   and the validity kinds exactly.
4. Order within a sitting (`order`): rejection sampling of permutations, at most 200,000 attempts, with constraints: no two
   consecutive test trials from the same programme; no three consecutive trials of the same kind; no run of more than 6
   consecutive test trials (so validity trials are spread). If no order is found the build stops; the constraints are
   never relaxed.

9.5 Clips. Cut (7.1), E gain (L1), then fade, dither, WAV:
- fade: raised cosine over 640 samples (20 ms) at both ends, `sin(0.5 * pi * (arange(640) + 0.5) / 640) ** 2`, on every clip
  including REF;
- dither: TPDF, `d = rng.random(n) - rng.random(n)`, `rint(y + d)` clipped to int16, the stream of section 9.3. Every clip
  has its own stream, so the two copies of an identical pair differ in the last bits (max 2 LSB in FC10) and no
  payload equals any arm array;
- WAV: `wave` module, mono, 32,000 Hz, 16 bit, 44-byte header, mtime 2026-12-05T12:00:00Z;
- names: `<trial id>_1.wav` (plays first) and `<trial id>_2.wav`, trial id = `s<sitting>_<position>` (position = place in the
  seeded order). Nothing in a name, a header, an mtime or a zip entry depends on arm, excerpt, programme or kind;
- kit: one zip per sitting, ZIP_STORED, fixed timestamps (1980-01-01), entries sorted by name, plus the sheet (Appendix A).

9.6 Blinding and custody timeline.
1. Freeze commit: this spec, the generator, the scorer, the pins.
2. Replay of the registered block, `selection.json` built and committed with its hash. No audio exists yet.
3. Build the kit once (`attempt 1`). The key and the per-arm arrays stay under `work/listen-m1/<session>/_internal/` (untracked,
   never sent to the owner). Commit only `sha256(key.json)` and the sha256 of each kit zip, in
   `results/listen/custody.json`. NO hash of any arm array, G.192 stream or span decode is committed before the last
   sitting is saved (a hash of an arm array would unblind a clip by hashing: this is exactly what the first GAPONLY
   kit commit exposed, per the comment on WAV_POLARITY in `gaponly_listen.py` (committed at b1d70fae) and the commit 4fc06b78 it
   names; here the per-clip dither makes payloads unique and the rule keeps those hashes out of git until after scoring).
4. Send the kit to the owner as files (no repository copy). No wav or flac under a tracked directory (B11).
5. Sittings. Two, separated by at least 1 hour (a day is better); each in one go, volume fixed. The first answer of each
   trial is final.
6. The owner saves `answers-<session>.csv` and commits it BEFORE opening the key. Only then is the key released to the
   scorer. The scorer checks `sha256(key.json)` against `custody.json`.
7. Scorer output, key.json, selection.json, answers and custody are committed together.
8. No rebuild after an answer exists. If a build is found broken before any answer, it is rebuilt with the same SALT
   (attempt 1) and the reason is written to custody.json. A second session (attempt 2, new SALT) is allowed only under
   OQ12.

## 10. Answers CSV

One file, `results/listen/answers-<session>.csv`, UTF-8, LF, header exactly
`trial,sitting,answer,saved_utc,note`, one row per trial in any order, written by the owner (Appendix A tells how).

| column | rule |
|---|---|
| trial | one of the key's trial ids, exactly once |
| sitting | 1 or 2, equal to the key's sitting for that trial |
| answer | exactly one of `first`, `second`, `tie`, `void` (lower case) |
| saved_utc | ISO 8601 UTC or empty |
| note | free text (csv quoting allowed); by convention the first row of each sitting names the playback chain and states whether the volume was fixed |

`first` = the clip that plays first is better, `second` likewise, `tie` = cannot tell or equally good, `void` = the trial
could not be judged (interruption, wrong file, playback fault). Not allowed: missing or extra trials, duplicates,
other values, answers for a sitting that was not played (reported INCOMPLETE).

## 11. Scorer

`listen_session.py score --key KEY --answers CSV --out DIR`. Deterministic, no random numbers, scipy only for
exact binomial limits.

11.1 Structure. The key hash equals custody.json; trial ids of the CSV equal the key's; every answer legal; sittings match.
Else status INCOMPLETE (no verdict). Voids: more than 3 in all -> status DISCARD (too many unjudged trials).

11.2 Mapping. For each trial, the answer and `ref_first` give the preferred side: `a` (S, REF, or the first copy for VI),
`b`, `tie` or `void`. Validity gate (every threshold fixed here):

- G1 floor rejected: over VF-S and VF-R (8 trials), n1 = non-void trials, c1 = trials answered `a`. Pass iff
  c1 >= n1 - 1 AND the count of `a` in VF-S >= min(3, non-void VF-S) AND the count of `a` in VF-R >= min(3, non-void VF-R).
  A tie on a floor trial is not a rejection.
- G2 reference not beaten: over VR (6 trials): count of `a` (REF) >= 3 AND count of `b` (S_dev) <= 1.
- G3 identical pairs are ties: identical trials = VI plus every T-C trial with `null`; n_id = non-void; pref = answers `a`
  or `b`. Pass iff pref <= floor(n_id / 3).
Any gate failed -> status DISCARD, "too coarse", with the three results printed. Nothing else is computed or printed
as a verdict.

11.3 Per programme and alternative (status VALID only). For programme p and X in {C, E}: the trials of kind T-X in p that
are not null and not void are the informative ones, n = a + s + t; s = answers `a`, a = answers `b`, t = ties. Verdict:

- FAIL iff a > s;
- PASS otherwise (including a = s, including all ties);
- NOT_TESTABLE_IDENTICAL if every T-C trial of p is null (X = C only);
- NO_ANSWERS if the trials exist and every one is void.
A programme fails if either of its two verdicts is FAIL. Thin programmes (a_p < 3) use the same rule and are flagged,
never exempted. Frequencies are separate programmes.

11.4 Listing. Every answer `b` of a non-null T-C or T-E trial, whatever the verdict of its programme, is printed as a
row: trial id, sitting, position, excerpt id, frequency, programme start_utc, alternative, counters (c0 .. c0 + 7), the 8
status letters, gap_words, fill_slots, and for E the applied gain and L_S, L_E. Ties are not listed (they never fail);
their number is in the per-programme counts.

11.5 Calibration (informative, never a gate). From G3: r_hat = pref / n_id with the exact one-sided 95 % upper limit.
For each programme and alternative: n informative trials and P_noise_fail = P(a > s) when each trial is preferred to the
alternative with probability r_hat / 2 and to the shipped with probability r_hat / 2 (exact multinomial sum). It
shows how much of a FAIL a listener with that identical-pair noise would produce alone (FC8: at r = 0.10 and n = 7 it is
0.23 per programme and alternative, 0.79 over 3 programmes and 2 alternatives).

11.6 Session line. `CONDITION2_LISTEN` = NOT_MEASURED if status is not VALID or total excerpts < N_EX_MIN; FAIL if any
programme fails; PASS otherwise. Qualifiers printed with it: reduced session (total < 20), thin programmes, programmes
whose C half is NOT_TESTABLE_IDENTICAL (and the total of informative C trials), counts n per programme and
alternative, voids, r_hat. The scorer never writes a sentence about quality. The wording is section 12.

11.7 Output: `listen-result.json` (Appendix C) and a printed table. Same input, same bytes.

## 12. Honest limits (what a pass does and does not show)

One listener. The owner, who knows the policy and has heard these arms before. The result is that listener's blind
preference on these clips. It says nothing about other listeners, other nights or other programmes. A second listener
is OQ6; two listeners are scored separately and never pooled to rescue a failure.

Small numbers. About 20 excerpts in about 3 programmes, so 5 to 8 informative trials per programme per alternative,
and the two test trials of one excerpt share the S audio (not independent). With the agreed rule, a = 1, s = 0 already
fails a programme. For n = 7: a listener who is indifferent and always says tie never fails (and is stopped by G1 and G2);
a listener whose answers contain a little noise (5 % of trials each way) fails a programme against one alternative 23 % of
the time, and a session of 3 programmes and 2 alternatives 79 % of the time (FC8). A fail is therefore an alarm that is
listed and listened to again, not proof; a pass is real only because ties and silence are blocked by the validity gate.
Power in the other direction: if an alternative were truly preferred in half the excerpts and the shipped policy in 5 %
(n = 7) the rule catches it with probability 0.95 against that one alternative; a weak preference (30 % against 10 %)
0.72 (FC8).

What a VALID PASS shows. The owner, listening blind and in pairs, did not prefer conceal-only to the shipped policy, and
did not prefer estimator-alone (level-matched, L1) to it, more often than they preferred the shipped policy, in each
programme; the owner rejected the floors and was not beaten by the shipped policy on a development reference and called
identical clips alike. In words for the report: "In a blind pair session by one listener on N excerpts, the shipped
policy was not worse than conceal-only or estimator-alone in any programme."

What it does not show.
- That the shipped policy sounds good, or close to the broadcast original: the reference lives on development music.
- That the shipped policy is better than conceal-only on TCX- or HQ-heavy music. There the two are the same audio (FC3);
  the C half there is NOT_TESTABLE_IDENTICAL and must be reported so. The conceal-only half is measured only on the
  informative excerpts (ACELP fill in keyed groups); the report states how many.
- That an unmatched estimator would lose. The estimator is level-matched; unmatched it is about 11 dB quieter (FC5).
- Anything about long gaps. Eligibility needs a keyed first group, 4 keyed groups of 8 and no late or missing group; the
  excerpts are short gap stretches of one to four received-unkeyed groups, not outages. Outages are covered by the
  coverage numbers, not by ear.
- Anything about latency or the playout buffer: the render is the decision rule applied to the recorded slots.
- Any statement for the committer, role-1 key accuracy, or speech.
- Reproducibility across machines beyond the pins (section 3).

If the session is DISCARD or the excerpts are fewer than 12, condition 2 is "not measured on this capture", stated that way,
not as a pass.

## 13. Dry run on development data and tests

13.1 Dry run before the freeze (all outputs under `work/listen-m1-dry/`, untracked; every printed line carries PROXY;
nothing registered):
1. Adapters from development group sets: `work/devsets/dev0448.npz` (March, has a TCX-heavy programme 19:45-19:55 and
   mixed ACELP stretches) and `dev1246.npz`; `--proxy-policy gate-none`. The replay fields are synthesised from the
   set (counters, du, ks, accepted, in-time = present); `labels` from `mode_mix` on the units. Expected from the
   prototypes: dev0448 has one programme, 257 eligible windows, 11 selectable; dev1246 has no programme (FC6). So the dry
   run needs the Dec-4 merged pair too (for supply) and, when stage 2 of the replay exists, the Dec-4 dry-run output of
   ANALYSIS-SPEC 6.9 (`--dry-run-dec4`).
2. Panel: build the pilot panel (section 5) from the dev streams; REF, S_dev, FLOOR(R) with metrics (levels, LSD, rail).
3. Build the kit with `SALT = sha256("M1-LISTEN-DRY|...")` and all checks B1-B12; rebuild twice and compare hashes.
4. Score simulated answer files (ideal, alternative better, always tie, random, always first) and check the status and
   verdict of each (FC11).
5. Optional pilot sitting by the owner on the dry kit (OQ7): gives r_hat, floor and reference behaviour, clip format,
   timing. The owner's pilot answers are development data; they enter no registered number and fix no threshold that
   is not already frozen here, except where OQ4 or OQ8 is still open.

13.2 Tests (synthetic, no network, no registered data; stage-2 target `work/venv311/bin/python -m pytest
examples/dec05/m1-capture/tests/test_listen_session.py`):

| id | what | pass |
|---|---|---|
| L1 | eligibility on random status strings: every clause of 6.2, S5 count, first S1, edge windows | exactly the windows a naive reference implementation accepts |
| L2 | ranking and non-overlap on constructed lists (ties in gap and fill, equal c0 distance) | the order of 6.4; separation >= 25 |
| L3 | allocation: P = 1..8 programmes with n_p in {0, 1, 2, 3, 5, 9}; N_EX = 20 | rules of 6.5 including P_MAX, thin, shortfall, never more than 8 per programme |
| L4 | gap_words and fill_slots on a toy window with known S1, S2, S5 groups and word classes | the integers worked out by hand |
| L5 | arms on a toy keyed timeline: keep masks of S, C, FLOOR(S); C = S minus FILL and SOLVED | exact masks; C keeps only role 0 of keyed groups |
| L6 | E placement: runs with gaps, offset formula, silence in gaps, partition invariance (+-5 groups) | equal arrays |
| L7 | level rule L1: gains, clip to [0.125, 8], peak cap, silent S | exact |
| L8 | fade, dither, WAV: size 614,444, header, mtime, no rail, identical pair not bit-identical, zip stored | exact |
| L9 | trial list: counts, sittings (no excerpt with both test trials in one sitting), balance to within one, constraints of order, determinism, a different SALT differs | as 9.4 |
| L10 | scorer: structure errors, void limit, G1, G2, G3 on constructed answer sets at every threshold edge | status as 11.2 |
| L11 | scorer: a > s, a = s, all tie, null C, all void, thin programme, listing of every `b` | as 11.3 and 11.4 |
| L12 | scorer calibration: P_noise_fail against a brute-force enumeration | equal to 1e-12 |
| L13 | custody: key hash mismatch refused; no arm hash in the committed files | refused |
| L14 | end-to-end on a tiny synthetic span with a stub decoder: kit and scorer round trip with simulated listeners | status and verdict as expected |
| L15 | the generator refuses to build S as "shipped" when the v3 model or its hash is missing | refusal |
| L16 | selection and kit are byte-identical across two runs and with `--jobs 1` and `2` | equal sha256 |

## 14. Open questions (owner or Mythos; recommendation and cost; settle before the freeze)

OQ1. Meaning of conceal-only after the estimator withdrew from gaps (protocol section 1: received-unkeyed groups are
concealed, not estimated). Options: (a) C = role-0 exact, everything else concealed (E3 arm a) [recommended];
(b) C = everything concealed, nothing exact (a floor-type arm); (c) drop the C half. Cost: (a) makes C identical to S on
pure transform music, so the C half is untestable on TCX- and HQ-heavy programmes (FC3), reported as such; (b) is beaten
by anything and says nothing about the fill; (c) removes half of protocol section 6's text. Recommendation (a), null pairs
reported as NOT_TESTABLE_IDENTICAL and counted among the identical pairs.

OQ2. Add arm G (estimator in gap stretches only, gain-matched)? Not in the protocol; E3 killed the hybrid. Cost: +N
trials (80 in all, two sittings of 40, about 35 minutes) and a third alternative, which raises the multiplicity of the
agreed rule (FC8). Recommendation: off, and decide after the GAPONLY outcome: if the owner prefers the estimator in
real gaps there, add G before the freeze, not after.

OQ3. Level-match E to S (rule L1)? (a) match [recommended] (b) none. Cost: (a) one processing step on one arm, the listener
cannot see it, it makes S lose more often (stricter for S); (b) E is about 11 dB quieter in 92 % of dev windows, so a
loudness-biased listener passes the shipped policy by default and the E half becomes easy. Mythos to confirm: the
frozen default is (a).

OQ4. The agreed aggregation rule (a > s fails, ties ignored) is very noise sensitive at n = 5 to 8. Keep it, or adopt a
tolerance (FAIL iff a >= s + 2)? At n = 7 the false-fail rate per programme and alternative at noise 0.10 is 0.23 (rule) vs
0.035 (tolerance 2); over 3 programmes and 2 alternatives 0.79 vs about 0.19 (from 1 - (1 - 0.035)^6, independence assumed); power against a strong true preference
0.95 vs 0.86, against a weak one 0.72 vs 0.48 (FC8). The rule is the owner's (plan section 8, 2026-12-05); it is NOT changed here.
Recommendation: keep it for now, print the calibration of 11.5, and decide by the pilot's r_hat (OQ7): if the owner's
identical-pair noise exceeds 5 %, adopt tolerance 2. Cost of keeping: a likely listed fail that needs a second look;
cost of changing: a weaker catch of a real regression and a departure from an agreed text. Either must be frozen before
the registered session.

OQ5. Reference source: A (development panel, frozen default) or A plus B (broadcast truth if ever available). Cost of A: not
the broadcast content. Cost of B: does not exist now; cannot be a freeze dependency. Recommendation A.

OQ6. A second listener. Recommendation: optional; if available, the same kit under its own SALT, scored separately, never
pooled. Cost: one more person-hour per listener; no extra generator work.

OQ7. A pilot sitting on the dry kit before the freeze. Recommendation: yes (about 25 minutes). It gives r_hat, tests the
floors and the clip format, and settles OQ4 and OQ8 with data that is not registered. Cost: owner time and some
familiarity with the dev panel (the pilot panel is disjoint from the registered panel, section 5).

OQ8. Floor type. (a) frame-loss floors, Q_R = 0.90, Q_S = 0.80 [frozen default]; (b) noise at matched rms in the stretches
(GAPONLY style: trivially obvious); (c) a low-pass anchor. Cost of (a): FLOOR(S) is about 13.5 dB quieter than S (FC13),
a loudness cue; if the pilot shows the floor is rejected by loudness alone, Q_S = 0.50 (level -8 dB, LSD 11 dB) is the
fallback to freeze before the registered session. The choice between (a) values is made once, at the freeze.

OQ9. Does a programme whose C half is wholly identical pass the C half? The protocol says the shipped policy fails only
if an alternative is preferred; identical arms cannot be preferred. Options: (a) arithmetic pass, printed as
NOT_TESTABLE_IDENTICAL and never described as "better than conceal-only" [recommended]; (b) require at least one
informative C pair set of >= 5 trials in the capture before any statement about the conceal-only half; (c) require an
ACELP-containing programme. Cost: (a) can be over-read; (b) and (c) may leave the half unmeasured on a capture that has only
transform programmes.

OQ10. R1: `units_<kHz>.npz` in ANALYSIS-SPEC 6.2 (and R2: hidden-solver outputs recorded by the replay when the v3 gate is
shipped). Recommendation: accept R1 before the ANALYSIS-SPEC freeze. Cost of refusing: the generator duplicates the merge
logic and asserts against the csv; a mismatch stops the session.

OQ11. N_EX and per-programme n. Fixed at 20 (the protocol minimum), 3 to 8 per programme. More excerpts (for instance 30) would
raise power only slightly (n = 10: 0.98 / 0.79 against the strong / weak preference, FC8) and add 20 trials; the real limit
is supply (FC7: 21 selectable windows in a rough 25-minute Dec-4 span, supply on a music night unknown). Shortfall rule 6.5
is fixed. Recommendation: keep 20; do not lower any eligibility threshold if supply falls short.

OQ12. Repeat after a DISCARD (gate failed). Recommendation: one repeat with attempt 2 (new SALT, same excerpts), both
sessions reported with the DISCARD kept in the record; programme verdicts come from the valid session only. Cost: a second
look at the validity gate, which can only produce a valid session, not a better programme verdict; owner time.

## 15. Feasibility results (FEASIBILITY CHECK ON DEVELOPMENT DATA; method checks, not results)

All run with `nice -n 10`, on this machine, at HEAD 2a1545bc, reproducible with `proto/run_all.sh`. "S-proxy" = role 0 exact
plus role-1 fill (the v3 model is absent, so roles 2 and 3 are never solved).

FC1 class mix (dev0448, 7 counter windows; dev1246, 4): transform share and the ACELP share of roles 1-3 words in accepted
groups: dev0448 1.00/0 %, 1.00/0 %, 0.89/11.4 %, 0.83/17.9 %, 0.41/60.4 %, 0.98/1.8 %, 0.73/30.0 %; dev1246 0.29/68.5 %, 0.87/12.5 %,
0.29/70.6 %, 0.49/49.6 %. Transform-heavy music has almost no role-1 ACELP fill.

FC2 S-proxy vs C on dev0448, counters 43679422 to 43680000 (564 groups, 502 accepted): good slots S 7904, C 7530 (374 slots
differ, all role-1 ACELP fill); active-frame RMS -28.82 vs -28.84 dBFS; 12,968 of 34,740 frames have some sample differing
(decoder memory propagates the difference); 227 of 572 stride-1 windows of 8 groups contain a differing frame. Decode cost
9.2 s per arm for 564 groups (about 16 ms per group).

FC3 inside the dev TCX-heavy programme (mode_mix, 19:45-19:55, counters 43679266 to 43679765), the S-proxy and C outputs are
sample-identical over the part present in the set; the first differing frame is in counter 43679774, after the programme
ends. Of 72 non-overlapping 8-group windows of the 579-group span, 28 differ. On transform music the C half is a null.

FC4 estimator on the same span: 15.7 s for 564 groups (about 28 ms per group), no rail samples, one rendered file; windows of
8 groups rendered alone with +-5 groups of context equal the whole-span render in 4 of 4 random windows (max abs
difference 0).

FC5 levels (dev0448 span, 72 non-overlapping 8-group windows): windows with S above -50 dBFS: 50; E minus S rms difference median
-11.46 dB (p10 -12.22, p90 -3.64, min -12.44, max +0.91), 92 % beyond 3 dB; C minus S mean -0.00 dB, max 0.42 dB. Windows with S
at or below -50 dBFS: 22; S median -70.7 dBFS, E median -33.7 dBFS (E fabricates energy in near silence), hence the
near-silence replacement of 6.6.

FC6 selection rule on dev data (stand-in for replay output, speech excluded by TR_MIN): dev0448 has one programme (TCX-heavy,
10 min, label from mode_mix): 257 eligible stride-1 windows, 109 with gap_words >= 60, 0 with fill_slots >= 12, 11
selectable at MIN_SEP 25 (top by gap: 240, 180, 120, 120, 120, 60, 60, 60 words). dev1246 has no programme under the
thresholds (windows speech, mixed, speech, too few words). The dev sets are not capture-like (no deadline, no S5).

FC7 supply on a rough real night (Dec-4 merged pair, speech content, so only the supply of statuses is tested, 6140 kHz,
1287 groups: S1 506, S2 46, S5 266, S6 469): 196 eligible windows, 21 selectable at MIN_SEP 25 (16 with gap >= 60), 102
eligible with gap >= 60, longest run of consecutive complete groups 23. Variants: no S5 allowed 134 / 17 / 13; last group
also S1 124 / 17 / 13; MIN_S1 3 134 / 17 / 13; MIN_SEP 40 196 / 15 / 13; MIN_SEP 8 / 12 / 16: 37 / 31 / 27 selectable. Supply is
thin on a rough night: about 0.8 selectable windows per minute of airtime (21 in 25.7 minutes). In this check S5 groups
count 20 gap words each (the held-unit counts of the real replay output were not available), which does not change the
test gap_words >= 60.

FC8 properties of the aggregation rule (no data; exact sums): fail iff a > s, ties ignored. Per programme and alternative, n = 5 / 7 /
10: noise 0.10 (each side 0.05): 0.186 / 0.229 / 0.275; noise 0.33: 0.344 / 0.369 / 0.391; random 3-way answers 0.395 / 0.410 / 0.424;
shipped truly better (0.5 vs 0.05): 0.021 / 0.012 / 0.005; alternative truly better (0.5 vs 0.05): 0.906 / 0.952 / 0.982; weak
(0.3 vs 0.1): 0.649 / 0.718 / 0.788. Session level (P programmes, 2 alternatives, n = 7): P = 3 noise 0 / 0.1 / 0.33: 0.000 / 0.791 /
0.936; P = 4: 0.000 / 0.876 / 0.975. Tolerance variants (a - s >= tol), n = 7 per alternative: tol 1 / 2 / 3 at noise 0.10: 0.229 / 0.035 /
0.003; noise 0.20: 0.321 / 0.093 / 0.017; power strong 0.952 / 0.856 / 0.672, weak 0.718 / 0.477 / 0.243.

FC9 validity panel on dev streams (10 windows of 8 groups from nov27, seashore, happy, well; selection by the section 5
rule): mean rms REF -22.6 dBFS, S_dev -24.2, FLOOR(0.90) -28.4; mean LSD against REF: S_dev 9.33 dB, FLOOR 22.05 dB. One of the 10
windows (seashore, group 15) had 2 rail samples across its three arms; under rule 6.6 it is replaced by the next eligible
window (the prototype did not apply the rail rule). Per-window values are in EVIDENCE.txt.

FC10 clip format: WAV 614,444 bytes = 44 + 2 * 307,200 for every clip; one distinct header over four test clips; two copies of
the same excerpt dithered independently differ by at most 2 LSB (not bit-identical); stored zip entries have equal sizes and
four distinct CRCs.

FC11 trial builder and scorer prototypes (synthetic excerpts 7 / 7 / 6 with 5 null C; throwaway code, same rules as sections
9 and 11): 60 trials, 30 per sitting; kinds per sitting T-C 10, T-E 10, VR 3, VI 3, VF-S 2, VF-R 2; balance within one (T-C
10 of 20 with the a-arm first, VF-S 2 of 4, VI 3 of 6); zero excerpts with both test trials in one sitting; order found in 1,334 and
197 attempts (cap 200,000); deterministic and salt-dependent. Simulated listeners: ideal (S always better than E, ties
elsewhere) VALID, all programmes PASS; E better than S in every T-E trial VALID, all programmes FAIL; always tie DISCARD
(G1 and G2 fail); random answers DISCARD. Validity gate pass probability under ASSUMED listener models (not measured):
honest 0.934, lazy-honest 0.520, sloppy 0.415, always tie 0.000, random 0.000, always first 0.000 (thresholds as in 11.2:
7 of 8, REF at least 3 and S_dev at most 1 of 6, at most a third of six identical pairs; the listener models are my
assumptions, not data).

FC12 render timing and causality (dev0448, S-proxy, 8 random windows): decoding from 10 groups of lead-in instead of from the span
start changes the window in 6 of 8 windows (rms difference up to 9.9 LSB; error energy median -35.8 dB of the window, one
window as large as its own energy); lead 0, 1, 2, 5 differ in 8, 8, 8, 6 of 8. A decode from the span start to the window end equals
the full-span decode inside the window in 4 of 4 windows (bit-identical). Hence the full-history rule of section 7.2.

FC13 FLOOR(S) on the dev S_proxy (active 8-group windows, 50): drop probability 0.5 / 0.8 / 0.9 of the kept slots: level versus S
median -8.2 / -13.5 / -16.6 dB, LSD versus S median 11.0 / 23.7 / 32.9 dB. Q_S = 0.80 matches the panel floor's LSD (22 dB);
the level cue is the reason for OQ8.

## 16. Unverified

- No registered data was read and nothing here is a result. The registered music supply (excerpts per programme) is
  unknown; the shortfall rule exists for that.
- The shipped S with the v3 gate was not run (model absent); roles 2 and 3 solved words are not exercised by any number
  above, so the number of slots where S and C differ on ACELP stretches is understated.
- The generator, the replay and `units_<kHz>.npz` do not exist yet; the field list was checked against the text of
  ANALYSIS-SPEC only. `labels_<kHz>.json`, the adapter keyed directory and `scheduler.load_keyed` on replay output were not
  exercised; the dev numbers use development group sets.
- No one listened. Whether an honest listener rejects FLOOR(S) and FLOOR(R), prefers REF to S_dev, and calls identical clips
  alike is untested; the listener models behind FC11 and the gate probabilities are assumptions.
- Whether the owner finds the dev panel representative of the broadcast, and whether the floor's level offset (FC13) is a
  usable cue, is untested (OQ7, OQ8).
- The estimator was run on dev data only; its behaviour on the registered music, and its quietness (FC5), may differ.
- Cross-machine bit identity of the decoder and the estimator is not claimed; same-machine decode was repeated and
  bit-identical (FC12).
- The prototypes used seeds different from the constants of section 9.3, so FC numbers are method-level.
- HEAD moved while this was written (2a1545bc to 82350b11, by other processes: the GAPONLY audit-fix commit b1d70fae and two
  automatic WIP snapshots, a4c4df39 and 82350b11, that already contain earlier drafts of this very file). This work ran no git
  command that writes; the spec does not depend on `gaponly_listen.py` and the pinned hashes were rechecked.

## Appendix A. Owner sheet (text sent with each kit)

You will hear 30 pairs per sitting, two sittings. In each pair the first clip plays, then the second; both are about 10
seconds of broadcast music. Say which sounds better as music coming from a radio: first, second, or tie (you cannot tell,
or they are equally good). Some pairs are two copies of the same clip; some pairs are clearly broken on purpose. Answer
each pair on its own. You may replay a pair as often as you like; your first answer stands.

Set the volume once at the start of a sitting and leave it. Use the same headphones or speakers for both sittings. Do not
open the key file, the kit's metadata or any analysis tool until your answers are saved and committed. If a pair could
not be judged (interruption, wrong file), answer `void`. Write your answers in answers-<session>.csv with the header
`trial,sitting,answer,saved_utc,note`, one line per pair, in the first line of each sitting write what you used to
listen and whether the volume was fixed. Do not edit the answers after the file is committed.

## Appendix B. key.json (sealed until the answers are committed)

```
{ "session", "salt", "seed", "spec_sha256", "selection_sha256", "replay_report_sha256": {kHz: sha256}, "pins": {...},
  "policy": {"shipped": true | false (false = PROXY), "config", "v3_model_sha256"},
  "excerpts": [ {id, frequency_khz, programme_start_utc, c0, statuses, gap_words, fill_slots, rank, replaced_for,
                 e_gain, l_s_db, l_e_db} ],
  "panel":    [ {id, source, source_sha256, start_group, q_r} ],
  "trials":   [ {trial, sitting, position, kind, excerpt_or_panel_id, programme, clip1_arm, clip2_arm, ref_first,
                 null, clip_serials: [k1, k2]} ] }
```

## Appendix C. listen-result.json (scorer output, deterministic)

```
{ "status": "INCOMPLETE" | "DISCARD" | "VALID", "reason", "key_sha256", "answers_sha256", "voids",
  "validity": {"G1": {n1, c1, vfs, vfr, pass}, "G2": {ref, sdev, tie, pass}, "G3": {n_id, pref, pass}},
  "r_hat": {value, upper95},
  "programmes": [ {frequency_khz, programme_start_utc, label, minutes, thin, n_excerpts,
                   "C": {verdict, n, shipped, alt, tie, null_trials, p_noise_fail},
                   "E": {verdict, n, shipped, alt, tie, p_noise_fail}, programme_verdict} ],
  "alt_preferences": [ {trial, sitting, position, excerpt, frequency_khz, programme_start_utc, alternative, c0,
                        statuses, gap_words, fill_slots, e_gain, l_s_db, l_e_db} ],
  "condition2_listen": "NOT_MEASURED" | "FAIL" | "PASS", "qualifiers": [...], "total_excerpts",
  "position_bias": {first_share_among_non_tie} }
```

## Appendix D. File layout

Tracked: `examples/dec05/m1-capture/LISTEN-SESSION-SPEC.md` (this file), later `listen_session.py`,
`tests/test_listen_session.py`, and under `examples/dec05/m1-capture/results/listen/`: `selection.json`, `custody.json`,
`answers-<session>.csv`, `listen-result.json`, `key.json` (after scoring). Untracked, never in the repository:
`work/listen-m1/<session>/kit/` (clips, zips, sheet) and `work/listen-m1/<session>/_internal/` (key before release,
arm arrays, span decodes, metrics). Dry-run products: `work/listen-m1-dry/`.
