# ROLE1-TRUTH-SPEC: truth for role-1 key bytes 12-15

Status: SPEC, stage 1, revision 1 after the independent stage-1 review of 2026-12-05
(`examples/dec05/m1-capture/spec-reviews/role1-review-stage1.txt`), written before any registered capture data exists.
For freezing by a commit that precedes the first registered block being analysed. Stage 2 implements it as
`examples/dec05/m1-capture/role1_audit.py` plus tests; this document is the contract and the implementation may not
choose anything this document fixes. Choices that belong to the owner or to Mythos are applied here with the
recommended option, marked inline as [PENDING DECISION <id>: owner|Mythos|both], and listed with question,
recommendation and cost of each option in the table "Pending decisions" in section 11; a frozen spec has that table
empty.

Names fixed by the orchestrator. The margin strata are M8HI (accepted, non-idle, margin8 >= ACCEPT_MARGIN = 5.0) and M8LO
(accepted, non-idle, margin8 < 5.0); stage 1 called them S5 and S0, and ANALYSIS-SPEC.md cites them as ROLE1:M8HI and
ROLE1:M8LO. The statuses S1..S7 belong to ANALYSIS-SPEC section 4.2 and are not used here. The group statuses of this
spec are I, V, W, Uc, U, NF, D, N (section 3.4); report items are T1..T10 (section 6); pending decisions are R1..R11
(section 11).

It instantiates protocol section 7 (`docs/M1-protocol-2026-12-05.md`: "M1 reports their accuracy separately, and
requires the full eight-column margin wherever role-1 bytes are used") and the open row of the capture plan section 5
(`docs/M1-capture-plan-2026-12-05.md`: "truth for role-1 key bytes 12-15: open question"). It changes no word of
either. A change to a frozen text that this spec needs is raised as a numbered amendment request in section 11.

Every number in sections 0, 1, 5, 6.8 and 7 marked FEASIBILITY comes from cheap checks on development data. They show
that the method runs and what to expect. They are not results and may not be cited as evidence about the registered
capture (rule W7). Every such number is a function of the committed fixtures in
`examples/dec05/m1-capture/results/spec-evidence/role1/` (called "the fixtures" below; index and regeneration in 7.0);
this spec cites the fixtures and no session scratch file.

## 0. Decisions in one table

| # | Decision | Fixed value |
|---|---|---|
| D1 | Primary truth source | A1: CRC-16 of text records re-assembled from the keys as used (section 3). Reference-free. A CRC-valid record (status V) is independent of the solver language model and of the codec. W and Uc use the language model (localisation, 3.7) and are not independent of it. |
| D2 | Secondary sources | A2 dictionary confirm (status D): weak, supplementary, never in the headline [PENDING DECISION R2: Mythos]. B near-fill refutation (status NF): in the headline as a failure, and it takes precedence over D (3.4). |
| D3 | Diagnostics, never in a bound | Tier C codec syntax gate on role-1 words (with a pre-fixed withdrawal threshold, 4.3), optional Tier D reference labels, the margin itself. |
| D4 | Rejected as truth | Two-receiver agreement, key-schedule structure, consecutive-group continuity, UTF-16 validity, near-match of blocks. |
| D5 | What is audited, and what the receiver does | Accepted non-idle groups with M8 >= 5.0 (M8HI), per capture and frequency, keys exactly as the replay used them. M8LO is reported (counts and role-1 exposure) and never carries a claim. Role-1 fill must be gated by M8 >= 5.0 (rule RF, 1.5); the shipped receiver as built does not do that, and the headline sentence says so [PENDING DECISION R5: owner]. |
| D6 | Headline | The CRC-only count: V groups plus failing groups (n_crc = V + F_cons). One-sided exact Clopper-Pearson 95 % upper bound on the failing fraction of carousel texts (cluster level), on the conservative failure count F_cons, with the adjudicated bound (F) beside it and the group-level bounds always printed [PENDING DECISION R1: both]. D and Uc counts, the D share of audited groups, and the supplementary bound that includes D are printed beside every bound. Unit: per capture and frequency, all nights in one call. |
| D7 | Wording tiers | By CRC clusters N_c and CRC coverage (n_crc / accepted M8HI), tested on unrounded values: bounded (N_c >= 299 and coverage >= 0.80), partial (59 <= N_c <= 298, or N_c >= 299 with coverage < 0.80), not measured (N_c < 59, zero accepted groups, or a gate, control or input failure) [PENDING DECISION R1: both]. |
| D8 | Controls and gates | Planted-error control (seed 20261205, 60 planted per frequency); grammar-validity gate (3.10); cluster-invariance gate (3.11). Any planted group left V or D invalidates the audit. |
| D9 | Read-out | The report states no pass of its own. The pre-committed read-out rule RR (6.9) turns the report into one fixed sentence per frequency [PENDING DECISION R3: owner]. |
| D10 | Honest fallback | Section 6.6, four fixed statements (FB1 to FB4). |
| D11 | Rounding | One rule everywhere: a printed percentage is 100 x value rounded UP to two decimals, ceil(v x 10000 - 1e-9) / 100. Every test (tiers, gates, withdrawal, RR) uses the unrounded value. |

Finding that shapes D6 and D7. The distinct carousel texts saturate, and the stage-1 cluster id counted every text
twice: header byte 0 bit 7 toggles on every carousel repeat (0x05 and 0x85). With the corrected id (3.3) the CRC
population holds 105 clusters on dev0448, 92 on dev1246 and 78 on the merged Dec-4 pair (FEASIBILITY, 7.1). On dev0448
the cumulative cluster count is 105 of 105 at 50 percent of the groups and on dev1246 89 of 92 (7.4). So on a fixed
carousel of 80 to 105 texts N_c stops growing with airtime, a zero-failure cluster bound cannot go below about 2.82
percent (105 texts) however long the capture runs, and the bounded tier (N_c >= 299) is unreachable unless the
registered capture carries about 300 distinct texts. Stage 1 quoted a floor of 1.4 percent; that was the double count.
Whether another night carries different texts is unmeasured; T10 measures it on the registered capture.

## 1. What bytes 12-15 are

### 1.1 Layout

* A group (counter c) has three phases (data units); each data unit is 716 bytes and ends in a CRC-checked
  text tail `du[698:714]`, 16 bytes = 8 UTF-16LE columns (column k = bytes 2k, 2k+1). Stream index of the tail
  of (c, phase p) is s = 3c + p. The same 16-byte key `ks[0..15]` masks the three tails of the group
  (plain tail = tail XOR ks).
* Each phase holds 20 EVS words (one mode byte plus 32 payload bytes), 60 words per group. Role = word index
  mod 4, so 15 words per role per group. Only payload positions KEYED = 0, 3, 6, ..., 30 (11 positions,
  j = 0..10) are masked.
* Role r uses `ks[11r + j]`. `ks[0..10]` mask role 0 (all eleven positions). `ks[11..15]` mask role-1 j0..j4 at
  payload positions 0, 3, 6, 9, 12. `ks[16..42]` (the rest of the role-1, role-2, role-3 masks) are hidden and
  are not recoverable from the text. The same `ks[11..15]` mask all fifteen role-1 words of the group.
* Bytes 12-15 are `ks[12], ks[13], ks[14], ks[15]` = role-1 j1, j2, j3, j4. `ks[12], ks[13]` are text column
  6; `ks[14], ks[15]` are column 7. Byte 11 (role-1 j0) is the high byte of column 5 (bytes 10 and 11)
  and is covered by the margin.
* Premise P1 (key-byte mapping): the text-key bytes `ks[11..15]` are the masks of role-1 j0..j4. Everything this
  spec says about "role-1 bytes" rests on P1. A CRC-valid record certifies the 16 text-key bytes; P1 is what turns that
  into a statement about role-1 payload bytes. P1 is listed as unverified in section 10, and 4.3 fixes in advance the
  codec-gate result that withdraws the sentence that depends on it.

### 1.2 What the existing gates see

* Acceptance (frozen, `scripts/group_text_keys.py`): role-0 EVS audit clean AND M05 >= 5.0 AND three phases present
  (or idle provenance). M05 = `margin_bytes0_11` = minimum over columns 0-5. M8 = `margin` = minimum over all eight
  columns, saved by the solver. M8 <= M05 always. The replay saves both as `margin5` and `margin8` in
  `keys_<kHz>.npz` (3.1).
* Bytes 12-15 are covered by neither M05 nor the role-0 EVS audit (which unmasks `ks[0..10]` only). Protocol
  section 7 therefore requires M8 >= 5.0 wherever role-1 bytes are used: role-1 fill, the optional TCX20
  committer, role-1 pseudo-hidden truth. This spec defines M8HI = accepted, non-idle, margin8 >= 5.0 and M8LO =
  accepted, non-idle, margin8 < 5.0. A group is idle iff margin8 == +inf (idle-provenance groups carry an exact key
  from the fixed idle message); it is status I (3.9) and belongs to neither stratum.
* margin8 is the eight-column margin of the best candidate (ANALYSIS-SPEC 3.4, margin_all8). Where `choice` > 0 the
  stored `ks` is a later candidate's key. The stratum test uses margin8 as saved; every accepted group with choice > 0
  is listed in T2 with its status. FEASIBILITY: no accepted group has choice > 0 on the three development rows.
* The solver's score never evaluates the record CRC: the CRC columns are scored with a flat 1/65536 mixture term and
  `crc16` is called only by the idle-message check (by grep of the file). That is why a CRC audit of its output is
  not circular.

### 1.3 Where role-1 bytes 12-15 are used in M1

* `scripts/keyed_listen.py`, role-1 ACELP fill (mode byte 0x50-0x9f): j0..j4 exact from `ks[11..15]`, j5..j10
  copied from the preceding role-0 word. This is the default use.
* Optional TCX20 role-1 `j5..j8` committer: off by default (protocol section 5).
* Role-1 pseudo-hidden truth (protocol section 7).
* Each use requires M8 >= 5.0 by protocol section 7 (rule RF, 1.5).
* Harm of a wrong byte, from the A1 byte-sensitivity table (`examples/nov30/byte-sensitivity/results.md`; taken
  from that document, not re-derived here): ACELP is hurt chiefly by j2 = `ks[13]` (harm 45-57; j1, j3, j4 cost
  2-7); TCX20 needs j2-j4 exact (22-32), j1 cheap; HQ needs j1 (61), j2-j4 27-33.

### 1.4 Replay keys versus batch keys

The audit input is the replay's keys (ANALYSIS-SPEC 3.4-3.6): the previous-unit hint, no next unit, and an isolated
per-candidate role-0 audit (one decoder call per candidate, no decoder history carried from other candidates or
groups). The batch harness that produced the Dec-4 reflabel `keys.npz` carries decoder history across candidates.
FEASIBILITY, merged Dec-4 pair (jl1edu 220059 + edo 220757; 552 merged complete groups; 506 replay-accepted; fixture
`causal_vs_batch.json`): the replay keys differ from the batch keys in three groups. Counter 44406372, byte 14: batch
key V, replay key W (an M8LO group, margin8 0.23). Counter 44407189, bytes 14 and 15: batch key W, replay key V.
Counter 44406886, bytes 0 and 1: batch key NF, replay key D (the history artefact, section 9 Q5). The replay key is
CRC-verified in one of the three (44407189), dictionary-confirmed in one (44406886) and the wrong one in one (44406372,
an M8LO group). So the audit input is always the keys as used (rule 3.1), never a re-solve.
Stage 1 compared five recordings with a history-carrying prototype and found two groups; that comparison is dropped.

### 1.5 Role-1 fill rule RF and the receiver as built

Rule RF (protocol section 7, instantiated): the role-1 fill, the committer and role-1 pseudo-hidden truth use
`ks[11..15]` of a group only if the group is accepted and margin8 >= ACCEPT_MARGIN (5.0); idle provenance passes
(margin8 = +inf). Every other role-1 slot of the group is concealed.

The shipped receiver as built does not implement RF. `scripts/keyed_listen.py` (`keyed_timeline`) uses `ks[11..15]`
for role-1 ACELP words in every accepted group, `examples/dec04/scheduler/scheduler.py` calls
`keyed_timeline(..., accepted, 'fill')`, and ANALYSIS-SPEC section 4.2 keeps S1 for all accepted groups and carries
the M8 test only as the sub-count S1_m8; neither receiver file reads margin8 (stage-1 review, grep over scripts,
examples/dec04 and examples/dec05/m1-capture; the two receiver files were checked again in this revision). So the receiver as
built applies role-1 fill in M8LO groups, the stratum where the audit finds wrong keys (FEASIBILITY 7.4: 8 wrong of 34
audited M8LO groups, against 0 adjudicated failures in M8HI). The change to the receiver (and to the ANALYSIS-SPEC S1
accounting) is a stage-2 conformance task owned by the orchestrator, not by this spec [PENDING DECISION R5: owner].
Until it is done: (a) T3 prints the role-1 fill words that M8LO groups contribute and the M8LO status counts next to the
M8HI headline; (b) the headline sentence states what the receiver as built does (6.5, field rf_gate); (c) the report
makes no claim about words taken from M8LO groups.

### 1.6 Receiver-independent reading of the bound

The bound is a bound on the key of groups that the replay accepted at M8 >= 5.0. It speaks about role-1 words only
under RF and P1. With the receiver as built, role-1 words from M8LO groups are outside every bound in this spec.

## 2. Source inventory

"Needs" is the number of audited carousel-text clusters (N_c) for a zero-failure one-sided 95 % bound (rounded UP, D11):
59 -> 4.96 %, 99 -> 2.99 %, 149 -> 2.00 %, 299 -> 1.00 %, 598 -> 0.50 %.

| Src | Measurement | Can prove | Cannot prove | Needs | False-pass risk | Role |
|---|---|---|---|---|---|---|
| A1 record CRC | Re-assemble fill-delimited records from keyed tails; CRC-16 of header+text equals the CRC field | The full 16-byte key of every group with a block fully inside a CRC-valid record (any one block pins all 16 bytes, so bytes 12-15) | Groups in no complete record (N). Anything about `ks[16..42]`, role-1 payload bytes j5..j10, audio | N_c >= 299 for 1 % | A wrong key passes only if the CRC aliases. Rank analysis: <= 2^-15 per record per wrong group (rank 15 for two block patterns, 16 otherwise; 7.2). Planted control: 0 of 180 planted groups stayed V or D (three development sets, 7.3) | Primary (V); headline |
| A2 dictionary | One of the group's three plain blocks equals (16 bytes) a seed block taken from a CRC-valid record elsewhere (>= 8 distinct byte values, not fill) | The key of that group, weakly | A block whose true text differs from the seed (digits mutate) | as A1 | A wrong key passes only if the solver's LM-plausible wrong text equals a known seed block. FEASIBILITY: 0.18 to 1.23 percent of (group, column) pairs for top-10 LM runner-up wrong keys (7.4). Disclosed mechanism, not zero | Supplementary (D); not in the headline |
| B near-fill | A block with 12-15 of its 16 bytes equal to 0xBB | Refutes: a fill block never carries 12-15 fill bytes with the rest wrong | Cannot confirm anything. Exact fill (16 of 16) is common and weak, not used | n/a | Natural false alarm none seen on dev (zero in V groups) | Failure (NF); in the headline; takes precedence over D |
| C codec gate | Traced EVS decoder on role-1 words unmasked with `ks[11..15]`, flags bfi or BER_detect | Refutes some errors: ACELP `ks[13]` (29 % of groups at >= 2 flags), TCX20 `ks[14]` strongly and `ks[11..13]` partly | Nothing sees ACELP `ks[11]`, `ks[12]`, `ks[14]`, `ks[15]`; TCX20 `ks[15]` barely; HQ sees none of `ks[14]`, `ks[15]` | n/a (refute only) | n/a (never confirms) | Diagnostic only (4.3); its V-group false-alarm rate tests premise P1 |
| D reference labels | `examples/dec05/reflabel` labels where an aligned reference stream exists | Agreement of `ks[11], ks[12]` only | `ks[13..15]`. Has its own failure rate (2.6 % on Dec-4 labels) | many | high | Optional diagnostic, never in a bound |
| M8 margin | Solver internal score gap | Nothing (it is the decision under test) | Everything | n/a | n/a | The gate, defines M8HI |
| rejected | Two-receiver agreement | nothing: both receivers hold identical data units (merge dropped 0 conflicting units on Dec-4) | | | | not evidence |
| rejected | Key-schedule structure, consecutive-group continuity, UTF-16 validity, near-match | none holds a sound refutation or confirmation: near-match of 12 of 16 equal bytes between non-identical blocks is common because bulletin digits mutate | | | | not used |

Reference-free test with real power: yes, A1 (with A2 and B as supplements). It is specified in full in
section 3. The codec gate has partial refutation power only and is never a truth source.

## 3. The audit (normative)

### 3.1 Inputs

Per frequency, one call over the whole capture at that frequency: every block of the block manifest (`block.json`
spans, committed before decoding) that has a cell at that frequency, all nights together. The audit refuses a block or
frequency that is not in the manifest. It reads, from the replay output tree of ANALYSIS-SPEC 6.2:

* `report.json`: the frequency's `valid` flag. A frequency whose report has valid = false is refused and listed
  "not measured" (FB2, reason valid_false).
* `keys_<kHz>.npz`, fields: `counters` (N,) int64 ascending; `ks` (N,16) uint8; `accepted` (N,) bool, as the replay
  applied it (in-time keys only); `margin5` (N,) float64 = M05; `margin8` (N,) float64 = M8 (+inf marks idle
  provenance); `choice` (N,) int; `t_complete_ns` (N,) int64; `prev_used` (N,) bool.
* `units_<kHz>.npz`, fields: `counters` (M,) int64; `phases` (M,) int8 in 0..2; `du` (M,716) uint8, the merged data
  unit exactly as the replay passed it to the solver; `held` (M,) bool; `in_time` (M,) bool; with the JSON sidecar
  `units_<kHz>.json` written by the replay (frequency, admission cutoff t_ref + 4000 ms with LAMBDA = 0, and the replay's
  own sha256 of the npz, which the audit checks). The audit uses the rows with held and in_time true. It never
  re-merges or re-orders units and never applies a first-copy rule (conflicting units were already dropped by the
  replay, ANALYSIS-SPEC 3.3).
* Padding rule: the audit works over the union of the counters of both files; a counter with a units row and no keys
  row gets accepted = false and ks = 0 and has no entry in the block table. An accepted group must have its three
  phases in the units file; if one is missing the frequency is refused (FB2, reason units_incomplete) and the counters
  are listed.
* `groups_<kHz>.csv` (columns window_ms, edge, prov) for the T8 music windows and a prov versus margin8 consistency
  check (a disagreement is listed in T9, no effect on statuses); `labels_<kHz>.json` for the music windows.
* The frozen `models/kcbs-text-keys-v1.npz` (sha256 `a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321`),
  used only by the localisation 3.7. `ACCEPT_MARGIN` is imported from `scripts/group_text_keys.py` and asserted equal
  to 5.0.
* If `margin8` is not in the keys file the audit does not run and the report says "audit not available" (FB2,
  reason margin8_missing).

### 3.2 Block table

For every accepted group c (any stratum, idle included) and phase p: `blk[3c+p] = bytes(du_c_p[698:714] XOR ks[c])`
(16 bytes), where `du_c_p` is the in-time unit of (c, p). Unaccepted or absent groups have no entry. Idle groups'
blocks are in the table (their key is exact by the idle route); the idle group itself is status I.

### 3.3 Records

F = 16 bytes of 0xBB (fill). Scan stream indices s in ascending order. A record starts at s+1 when `blk[s] == F`
and `blk[s+1]` exists and is not F. Header bytes (b0, b1) = first two bytes of `blk[s+1]`:

* skip if `b0 & 0x58 != 0`;
* L = ((b0 & 7) << 4) | (b1 & 0x0F); skip unless 2 <= L <= 92 and L is even;
* nb = ceil((L + 4) / 16) blocks `blk[s+1] .. blk[s+nb]`; the record bytes R are their concatenation;
* state `incomplete` if any of the nb blocks is missing; else CRC = `binascii.crc_hqx(R[:L+2], 0xFFFF) XOR 0xFFFF`;
  state `crc_ok` iff R[L+2:L+4] equals CRC big-endian, else `crc_fail`.
* Cluster id of a record = SHA-256 of `bytes([R[0] & 0x7F]) + R[1:12]` (12 bytes: record byte 0 with bit 7 cleared,
  then bytes 1 to 11); compared as the full digest, printed as the first 16 hex digits. Record byte 0 bit 7 is not part
  of the grammar (the header test uses bits 3, 4 and 6, L uses bits 0 to 2) and toggles on every carousel repeat of
  the same text (0x05 / 0x85 on dev), so it is masked. The id is a proxy for a text, not a proof; gate 3.11 checks the
  proxy on every capture. The solver's outcome on a group is a function of its plaintext (its score never sees the key),
  so failures repeat with the text. FEASIBILITY: the five dev0448 failing records at 323-group spacing are one text
  (one cluster id, with b0 alternating 0x85 and 0x05).

A block is "fully inside" a record iff 16 (k + 1) <= L + 4 for its index k in the record (so every byte of it is
header, text or CRC and is covered by the CRC).

### 3.4 Statuses (one per accepted group; precedence top to bottom, first match wins)

1. I: idle (margin8 == +inf). Evaluated first: an idle group is never V, never a suspect, never planted and is
   excluded from every count (3.9).
2. V: some block of the group is fully inside a `crc_ok` record. Cluster = cluster of the lowest-stream-index such
   record. (For W, U and Uc the cluster is that of the lowest-stream-index failing record in which the status was
   established: for W the record that gave the unique repair, for U and Uc the first failing record containing it.)
3. W: the group is a suspect (3.5) and, for some failing record containing it, has a unique plausible repair of
   that record (3.7). Failure.
4. Uc: a suspect, not W, with a fully inside block in some failing record in which another suspect has a unique
   plausible repair of that record. Cleared by attribution: counted in the conservative failure count only.
5. U: a suspect, not W, not Uc. Failure (unresolved).
6. NF: not I, V, W, Uc or U, and one of its three blocks has 12-15 bytes equal to 0xBB. Failure, cluster id
   'nf' + counter. Because NF comes before D, a group with a near-fill block is NF even if one of its other blocks
   equals a seed block (B refutes A2). If a V group has a near-fill block the group stays V and is listed under
   "anomalies" (expected: none).
7. D: none of 1-6; one of its three blocks equals (16 bytes) a seed block at a different stream index. Seeds: blocks
   fully inside `crc_ok` records, >= 8 distinct byte values, not F. Cluster = cluster of the seed with the lowest
   stream index among the seed occurrences at other stream indices; if more than one block of the group matches, the
   block of the lowest phase decides.
8. N: none of the above. Not audited.

Audited = V + W + Uc + U + NF + D (status I excluded). FEASIBILITY: moving NF before D changes no status on any of the
three development sets (regression.json, summary_masked_dfirst versus summary_new).

### 3.5 Suspects

For each `crc_fail` record, every accepted non-idle non-V group owning a block of the record (fully inside or the
partial last block) is a suspect of that record. D and NF groups are suspects (they are not exempt).

### 3.6 Counts

Per stratum (M8HI, M8LO) and per frequency:

* accepted = non-idle accepted groups of the stratum. Audited = V + W + Uc + U + NF + D.
* Failures, adjudicated: F = W + U + NF. Failures, conservative: F_cons = W + U + Uc + NF.
* CRC population: n_crc = V + F_cons; n_crc_adj = V + F.
* Cluster counts: N_c = distinct cluster ids over the V and F_cons groups; x_c = distinct cluster ids over the F_cons
  groups; N_c_adj and x_c_adj the same over V and F groups; N_c_aud = distinct ids over audited groups (D included).
* Coverage (CRC) = n_crc / accepted; coverage (audited) = audited / accepted; both undefined when accepted = 0.
  D share = D / audited (undefined when audited = 0).

### 3.7 Localisation and attribution (diagnostic; decides W vs U/Uc only)

For a suspect g of failing record R, for each column col in 0..7 and each 16-bit value key16 != the current one,
form the key `ks'` equal to `ks[g]` with bytes (2 col, 2 col + 1) replaced by the little-endian key16; recompute
g's blocks that lie in R; L and nb are held fixed (they are not re-derived from a repaired header block); the
repair is CRC-valid iff R recomputed has a matching CRC. Plausibility gain of a repair = sum over the group's three
phases of `lp[u_p XOR key16] - lp[u_p XOR cur16]`, where u_p = little-endian 16-bit unit of the cipher tail column and
lp = `TextModel.lp_unit0` for column 0 and `TextModel.lp_unit` for columns 1-7 (the frozen model). Plausible iff
gain >= PLAUS = -10.0 nats. g is W iff exactly one CRC-valid repair is plausible; the localisation is that repair's
column and changed bytes. About 8 CRC-valid repairs exist for any suspect by chance (8 of 524,280; the CRC-valid count
is printed per W group, `crc_valid_repairs` in the fixtures), so plausibility and uniqueness do the work. It decides W
versus U versus Uc. Uc is the only status that lowers the adjudicated failure count without a CRC-valid record of its
own, and it depends on the language model; that is why F_cons is the headline count, F is printed beside it, and the
control reports false clears (planted groups ending Uc) and neighbours that turn W.

### 3.8 Output

`role1_truth_<kHz>.json` per frequency: input sha256s (keys, units, units sidecar, report, block manifest), model
sha256, parameter table (section 8), rf_gate value, gate results (valid, grammar 3.10, invariance 3.11), counts per
status in M8HI and M8LO, F, F_cons, N_c, x_c, N_c_adj, x_c_adj, N_c_aud, the bounds of section 5, both coverages, D share, tier,
per-group status table (counter, stratum, margin8, choice, status, cluster, localisation), anomalies list, near-fill
list, choice > 0 list, the control results of section 4, the Tier C results, the T10 per-night table.

### 3.9 Idle provenance

An idle group's key came from an exact match to the fixed idle message plus CRC (a verified key by another route).
It is status I, listed, excluded from audited, M8HI, M8LO and every bound. The audit never uses provenance as evidence
for any other group. (FEASIBILITY: no idle group on the three development rows, so this rule is untested on data.)

### 3.10 Grammar-validity gate

Evaluated after the records are parsed and before any localisation or failure count. Let parsed = crc_ok + crc_fail
records (incomplete excluded) over all accepted groups of the frequency. The gate passes iff crc_ok >= 30 and
10 x crc_ok >= 9 x parsed (crc_ok at least 90 percent of parsed). If it fails the frequency is reported
"grammar-unverified": FB2 with reason grammar_unverified, the record-state counts and the V, D and N group counts
are printed, localisation is skipped, and no failure count, bound or tier is published (a high crc_fail share would
otherwise be read as key failures, or explained away, at the analyst's discretion after seeing the data). The numbers
were fixed from development data before any registered data: crc_ok share 98.84 % (423 of 428 parsed), 99.59 % (241
of 242) and 98.42 % (124 of 126); crc_fail share 1.17 %, 0.42 %, 1.59 % [PENDING DECISION R10: owner].

### 3.11 Cluster-invariance gate and evaluation order

Over the `crc_ok` records of the frequency: ids = distinct cluster ids (3.3); texts = distinct SHA-256 of
`R[2:L+2]` (the record without its two header bytes). The gate passes iff 10 x ids <= 11 x texts (ratio at most 1.10).
If it fails, the cluster-level bounds and the tier are withdrawn (H_c, A_c, P_c not published; FB2 with reason
cluster_id_invariance); the group-level bounds, which do not use the cluster id, are printed alone with the sentence
"cluster level withdrawn; groups of one text are not independent". The line "ids <ids>, texts <texts>" is printed
in T9 on every capture. FEASIBILITY: with the masked id 108 ids for 107 texts (dev0448), 92 for 92 (dev1246), 78 for 78
(Dec-4 merged); the stage-1 id (no mask) gives 213, 173 and 100 ids for the same texts and fails the gate on all three
[PENDING DECISION R10: owner].

Evaluation order: (1) report valid, manifest, inputs, padding; (2) block table and records; (3) grammar gate;
(4) invariance gate; (5) statuses with localisation; (6) planted control; (7) counts, bounds, tier, sentences, RR;
(8) Tier C (4.3). A failure at step n skips the steps that need its output and prints its FB statement.

## 4. Controls and diagnostics

### 4.1 Planted-error control (mandatory, per frequency)

Copy the keys; `rng = numpy.random.default_rng(20261205)`:

1. S = the list (Python ints) of row indices i of the counter-sorted keys table with accepted[i], not idle and
   margin8[i] >= 5.0 (M8HI only; idle groups are not plantable), in ascending order; `order = rng.permutation(S)`.
2. Walk `order`; keep a group iff its counter differs by more than 4 from the counter of every group already kept;
   stop at 60 kept (if fewer than 30 can be kept, the control is "incomplete" and FB3 applies, with the incomplete
   wording).
3. For each kept group in kept order draw `t = int(rng.integers(0, 3))`: 0 one_byte: j = 12 +
   `int(rng.integers(0, 4))`, new = `int(rng.integers(0, 256))` redrawn until different from `ks[j]`; 1 one_column:
   col = 6 + `int(rng.integers(0, 2))`, for b in (2 col, 2 col + 1) in that order a new byte drawn the same way; 2
   both_columns: for b in 12, 13, 14, 15 in that order a new byte drawn the same way.
4. Re-run the whole audit (3.2-3.7, both strata, same units) on the modified keys. Report per kind: planted; flagged
   adjudicated (status W, U or NF); ended Uc (false clear); flagged conservative = flagged adjudicated + ended Uc;
   stayed V or D (false pass); ended N (blind); and, for planted groups ending W, whether the repair's key16 equals
   the original (diagnostic). Report the collateral: among the unplanted accepted non-idle groups of both strata that
   were V or D before planting, the number whose status changed, by new status: to W (neighbour-became-W: a spurious
   unique repair; the control requires 0 and the report prints it), to Uc, to U, to NF, to D, to N.
5. d_hat = flagged conservative / planted; d_lo = Clopper-Pearson one-sided 95 % lower bound
   (`scipy.stats.beta.ppf(0.05, k, n - k + 1)`, 0 if k = 0) with k = flagged conservative, n = planted.
6. Control failure: any planted group left V or D. Then the audit is invalid on this capture (FB3) and no bound is
   published. A neighbour-became-W count above 0 is reported, not a failure.

FEASIBILITY (7.3): 161 of 180 planted flagged over three sets, 0 left V or D, 0 ended Uc, 19 ended N (blind), 0
neighbours became W; d_lo 89.88 %, 87.59 %, 65.96 %.

### 4.2 Shuffled-key unit test (not part of the capture report)

Swap `ks` between random pairs of accepted M8HI development groups (seed 20261205); expect zero V and zero D among
swapped groups. Part of the stage-2 test suite (not run in this revision, section 10).

### 4.3 Tier C codec gate (diagnostic, never in a bound) and its audit report

For each M8HI accepted group (any status) and each family, build the slot stream exactly as `keyed_listen.py`
does (role 0 exact words; role-1 words of the family unmasked with `ks[11..15]` and j5..j10 copied from the
preceding role-0 word; roles 2 and 3 and other-family role-1 words erased; four erased spacer slots between
groups), and decode with `work/evs_traced/EVS_dec_traced` through `group_key_audit.decode_trace`, ONE decoder call per
group (no history carried between groups), flagging a kept frame when bfi or BER_detect is nonzero. A group is
codec-flagged iff: ACELP (mode 0x50-0x9f) >= 2 flagged role-1 frames and >= 3 ACELP role-1 words; TCX20
(0xfc-0xff) >= 1 flagged frame and >= 3 TCX20 role-1 words. HQ (0xf8-0xfa) is not used (it sees none of `ks[14],
ks[15]`).

Report (T7), per family: groups tested and codec-flagged among V, among D, among W/U/Uc/NF, among N, and the same
for M8LO groups. The rate among V is the false-alarm rate; flagged-among-N is the only new information the gate
gives about unaudited groups.

Pre-fixed withdrawal rule (tests premise P1 on the registered capture). Per capture, frequency and family let n =
M8HI V groups tested and k = those codec-flagged. If n >= 100 and 50 k > n (a V-group false-alarm rate above 2.0
percent), then P1 is not supported on this capture: FB4 applies and the final sentence of 6.5 is withdrawn. Reference
(FEASIBILITY, tierc_summary.json and derived.json): ACELP right key 3 of 759 M8HI V groups flagged (0.40 %; per set 2
of 179 = 1.12 %, 0 of 295, 1 of 285 = 0.36 %); TCX20 0 of 825. If P1 failed for all groups, ACELP would flag about 29
to 32 % of V groups (wrong `ks[13]` 29.43 %, wrong column 6 31.71 %). Operating characteristics of the rule
(binomial): at a true rate of 0.4 % the false-withdrawal probability is 0.78 % at n = 100, 0.02 % at n = 300 and
below 0.001 % at n = 759; at 2 % it is 32 %, 39 % and 45 %; at 5 % it is 88 %, 99.3 % and above 99.99 %; if a
fraction f of the tested groups violated P1 the 2.0 percent limit is crossed at f = 5.5 % [PENDING DECISION R10:
owner]. The rule withdraws a sentence only; it never changes a count.

### 4.4 Tier D reference labels (optional)

Only if a reference stream is aligned for the capture (`examples/dec05/reflabel`, run exactly as its README states):
report agree and disagree counts for `ks[11], ks[12]` per frequency. No bound, no wording beyond the counts
[PENDING DECISION R9: owner].

## 5. Statistics

* Exact one-sided 95 % upper bound u(x, n) = 1 if x >= n else `scipy.stats.beta.ppf(0.95, x + 1, n - x)`.
* Headline (M8HI, per capture and frequency): cluster level H_c = u(x_c, N_c) and group level H_g = u(F_cons, n_crc),
  on the CRC population V + F_cons (3.6). The headline bound is H_c.
* Adjudicated, printed beside the headline: A_c = u(x_c_adj, N_c_adj) and A_g = u(F, n_crc_adj).
* Supplementary (includes D; never quoted without the D share): P_c = u(x_c, N_c_aud) and P_g = u(F_cons, audited).
* D share = D / audited is printed beside every bound; the CRC coverage and the tier beside every bound (W3).
* S-bound (supplementary, coverage-free): `u(F_cons, accepted_M8HI) / d_lo`, d_lo from 4.1 (unrounded); joint confidence
  >= 90 % (two 95 % one-sided pieces). It covers wrong keys of the planted kinds that fell into N, and it is group
  level. It assumes that real wrong keys are detected at the planted rate d_lo. Planted keys are random in bytes 12-15
  and drawn uniformly over M8HI; real solver errors are LM-plausible alternatives and not uniform (the planted groups include
  baseline-N groups: 6, 2 and 9 of 60 on the three development sets). The S-bound may not be quoted without this
  sentence.
* M8LO carries counts only: no bound, no tier, no S-bound.
* Unit: per capture and frequency; all nights of the capture are in one audit call (3.1). Bounds are never pooled across
  frequencies or captures. Per-night counts are a companion (T10) and carry no bound; N_c is counted once, over the whole
  capture.
* Rounding: counts as integers; every printed percentage is rounded UP to two decimals (D11); tests use the unrounded
  value. For a lower bound (d_lo) and for coverage the printed value can therefore exceed the exact one by up to 0.01
  percentage points; the S-bound is computed from the unrounded d_lo.
* Zero-failure table (rounded UP, fixture `zero_failure.json`): N_c = 59, 78, 92, 99, 105, 149, 299, 598 give 4.96,
  3.77, 3.21, 2.99, 2.82, 2.00, 1.00, 0.50 percent; one failing cluster at N_c = 59, 78, 92, 105, 299 gives 7.79, 5.94,
  5.06, 4.44, 1.58 percent.
* The cluster unit assumes clusters are independent and that failures are a function of the text. Neither is
  proven (section 10).

## 6. The published report

### 6.1 Population

Per capture and frequency (kHz), per stratum M8HI and M8LO, from section 3 counts. Idle groups are listed apart.
Dev data never appear in this report except in the fixed-label feasibility sentence of rule W7.

### 6.2 Table T1 (fields, every frequency, both strata)

accepted; V; D; W; U; Uc; NF; N; I (once per frequency); audited; n_crc; coverage (CRC); coverage (audited); D share;
F; F_cons; N_c; x_c; N_c_adj; x_c_adj; N_c_aud; and, for M8HI only: headline bounds (H_c, H_g), adjudicated bounds
(A_c, A_g), supplementary bounds (P_c, P_g), S-bound with its assumption sentence (section 5), tier (6.4).

### 6.3 Companions (all required)

* T2 Localisation: for each W, the column, changed bytes, plausibility gain and CRC-valid repair count; a histogram
  over bytes 0..15; the NF near-fill list with the differing byte positions (a near-fill failure whose differing bytes
  lie in columns 0-5 is also listed as "role-0 key suspect"); every accepted group with choice > 0 (counter, choice,
  margin8, status); anomalies (a V group with a near-fill block).
* T3 Exposure: the role-1 ACELP fill words (mode byte 0x50-0x9f, role-1 words = word index mod 4 equal to 1)
  counted from the mode bytes of `du` (MODE_POSITIONS of `scripts/group_key_audit.py`), by stratum (M8HI, M8LO, idle)
  and status, over every accepted group; the share of M8HI words in V or D groups; the M8LO words as a share of all
  role-1 fill words (what the receiver as built uses beyond RF), with the M8LO status counts; committer words if the
  committer is on (default off).
* T4 Representativeness: audited versus not audited among accepted M8HI groups, by 30-minute block (blocks anchored at
  the capture start, UTC: block k covers [t0 + 30 k minutes, t0 + 30 (k + 1) minutes) with t0 the start of the earliest
  block of the frequency in the manifest and the group time `t_complete_ns`) and by M8 band [5,10), [10,20), [20, inf);
  counts only, no test.
* T5 Replay versus batch diff: if both key sets exist, the groups where any key byte differs and the status of each
  under each key (as `causal_vs_batch.json`).
* T6 Planted-error control (4.1) with the neighbour-became-W count, and the shuffled-key unit-test status.
* T7 Tier C table and the withdrawal check (4.3); Tier D (4.4) if run.
* T8 Music-programme subset: T1 restricted to M8HI groups whose three phases lie inside the windows of the music row
  of ANALYSIS-SPEC 4.4 (the three music labels together in `labels_<kHz>.json`, registered in plan section 3), non-edge
  windows only (ANALYSIS-SPEC 1.4 excludes edge windows from every row); the tier wording applies to the subset on its
  own N_c and coverage, and carries the caption of ANALYSIS-SPEC A4, "conditional on being recognised as music".
* T9 Gates, records and inputs: record states (crc_ok, crc_fail, incomplete), grammar gate numbers (3.10), the
  invariance line (3.11), parameter table, input hashes, anomalies, conflicts, the prov versus margin8 check.
* T10 Per-night companion (no bound): per frequency and per night (the UTC date of the start of the manifest block
  that contains `t_complete_ns`): blocks, accepted M8HI, V, D, W, U, Uc, NF, N, n_crc, the clusters seen that night and
  the clusters first seen that night (in date order). It shows whether a different night carries different texts. N_c
  is not additive over nights and nothing here is a bound.

### 6.4 Tiers

Evaluated on M8HI, per capture and frequency, and separately for the music subset (T8), on N_c and the coverage (CRC)
of 3.6, tested on unrounded values [PENDING DECISION R1: both].

* Bounded: N_c >= 299 and coverage >= 0.80.
* Partial: 59 <= N_c <= 298, or N_c >= 299 with coverage < 0.80.
* Not measured on this capture: N_c < 59; or accepted = 0 (coverage undefined, tier not measured); or the planted
  control failed or is incomplete (FB3); or inputs missing, invalid or inconsistent, grammar-unverified, or the cluster
  gate failed (FB2).

The tier names the wording permitted; it does not decide a pass.

### 6.5 Required headline sentence (fill the fields; do not rephrase the limits)

"Role-1 key bytes 12-15, <freq> kHz, capture <id> (<nights> nights): of <n_acc> accepted groups with M8 >= 5.0 (M8HI),
<n_crc> (<cov> %) were checked by the record CRC: <V> CRC-verified and <F_cons> failing (<F> if groups cleared by
attribution are not counted). One-sided 95 % upper bound on the failing fraction of carousel texts: <H_c> % over <N_c>
texts (<A_c> % with the adjudicated count); group level <H_g> % (<A_g> %). Groups confirmed only by the dictionary,
which are not part of these bounds: <D> (<Dshare> % of the <n_aud> audited groups). Tier: <bounded|partial>. <RF
sentence> This CRC-verifies the 16-byte key of the <V> verified groups, which contains bytes 12-15. It does not verify
unchecked groups, the M8 < 5.0 stratum (M8LO), the hidden role-1 bytes or audio quality."

RF sentence, chosen by the field rf_gate (command line `--rf-gate as_built|gated`, default as_built; gated requires the
stage-2 conformance test of rule RF to have passed, with its id and sha256 printed):

* as_built: "The shipped receiver as built applies role-1 fill to every accepted group, including <n_lo> role-1 fill
  words (<s_lo> % of <n_all>) taken from the <g_lo> accepted M8LO groups, where the audit found <F_lo> failing of
  <n_crc_lo> CRC-checked groups; those words are outside these bounds."
* gated: "The receiver applies role-1 fill only in M8HI groups (rule RF; conformance test <id>, sha256 <sha>); the <n_lo>
  role-1 words of M8LO groups are concealed."

### 6.6 Fallback statements (fixed text, used verbatim)

* FB1 (F_cons > 0): "The audit found <F_cons> failing group(s) (<F> counting only groups not cleared by attribution) in
  <x_c> text(s) at <freq> kHz. The bound above is the statement; no reading of it as error-free is permitted."
* FB2 (not measured: tier not measured, report invalid, margin8 or units missing, zero accepted, no complete record,
  grammar-unverified, cluster invariance failed): "Role-1 key bytes 12-15 were not measured on this capture at <freq>
  kHz (reason: <reason>). The only protection that protocol section 7 asks for is the full eight-column margin M8 >=
  5.0, which is a filter and not a measurement, and the receiver as built <applies it only in M8HI groups|does not
  apply it to role-1 fill>. Any claim about role-1 accuracy rests on development data only and cannot bound this
  capture." Reasons are the fixed words valid_false, margin8_missing, units_incomplete, zero_accepted, no_crc_ok_record,
  grammar_unverified, cluster_id_invariance, tier_not_measured, block_not_in_manifest.
* FB3 (planted control failed): "The audit failed its own planted-error control at <freq> kHz (<k> of <n> planted
  groups left CRC-verified or dictionary-confirmed); its output is withheld and role-1 key bytes 12-15 were not
  measured on this capture." (incomplete): "The planted-error control could not be completed at <freq> kHz (<k> planted
  groups placed, at least 30 required); its output is withheld and role-1 key bytes 12-15 were not measured on this
  capture."
* FB4 (codec-gate false-alarm rate above the pre-fixed limit, 4.3): "The codec-gate false-alarm rate among CRC-verified
  groups at <freq> kHz was <k> of <n> (<rate> %) for <family>, above the pre-fixed limit of 2.00 %. That bytes 11-15 of
  the 16-byte text key mask role-1 j0..j4 is not supported on this capture; the sentence 'This CRC-verifies the 16-byte
  key ... which contains bytes 12-15' is withdrawn. The CRC counts above remain a statement about the 16-byte text key
  only."

### 6.7 Wording rules

* W1 "verified" only as the exact status V and only as "CRC-verified groups, <count>". Never for a population. D is
  "dictionary-confirmed", never verified.
* W2 Forbidden for populations: accurate, exact, error-free, zero errors, correct keys, guaranteed, proved.
* W3 Every bound is accompanied by N_c, coverage (CRC), the D share of audited and the tier. The S-bound is never quoted
  without its assumption sentence (section 5).
* W4 No pooling across frequencies or captures, or across strata; no extrapolation from audited to unaudited groups or
  from M8HI to M8LO or to other frequencies. Per-night counts (T10) never carry a bound.
* W5 The margin and the two-receiver agreement are never called independent evidence. Uc and W are not independent of
  the language model.
* W6 The conservative count F_cons is the headline count and F is printed beside it; the two are always both printed.
* W7 Development numbers (section 7) may only appear in a sentence that begins "Feasibility on development data
  (not evidence for this capture):".
* W8 The report states a pass, a ceiling or "default-on is supported" only through the fixed RR sentence of 6.9
  [PENDING DECISION R3: owner]; without an approved RR it states none of them.

### 6.8 What to expect, and the runtime budget (not a forecast)

Expected coverage and N_c (FEASIBILITY, fixtures `regression.json`, `loss_sim.json`): the carousel of the development
data holds about 80 to 105 texts, so N_c between 78 and 105 is the expected range if the registered carousel is as
fixed, and the zero-failure floors are then 3.77 % (78), 3.21 % (92) and 2.82 % (105). The registered tier is expected
to be partial at best; bounded needs about 300 distinct texts. CRC coverage on the lossless development rows is 84.53 %
(dev0448) and 90.82 % (dev1246) and on the real two-receiver Dec-4 merged pair 59.20 %. Loss-simulation outcomes
(M8HI population, group drop after keying; the five trials per scenario give ranges):

| Scenario (dev0448 / dev1246) | CRC coverage % | N_c | Tier under D7 |
|---|---|---|---|
| no loss | 84.53 / 90.82 | 105 / 92 | partial / partial |
| iid keep 0.67 | 41.27-43.98 / 41.18-47.83 | 79-85 / 46-63 | partial / partial or not measured |
| iid keep 0.45 | 11.03-23.96 / 14.01-26.74 | 24-41 / 13-27 | not measured / not measured |
| bursty (mean bad run 20 groups) keep 0.67 | 80.36-82.83 / 84.49-89.02 | 96-105 / 81-89 | partial / partial |
| bursty keep 0.45 | 71.56-76.20 / 81.37-85.32 | 84-101 / 63-79 | partial / partial |

Realism note. The simulation removes keyed groups after the key is solved: records then lose blocks, CRC-verified
groups turn dictionary-confirmed, and dictionary-confirmed groups make up 30 to 57 percent of audited groups (iid keep
0.67 and 0.45) against 3.25 and 3.99 percent without loss. Real loss removes units before keying, so the
surviving accepted groups are those that kept all three units, and loss in radio reception comes in runs (fades),
which the bursty rows imitate. The only real-loss data point (Dec-4 merged, two receivers, CRC coverage 59.20 %,
N_c 78) lies between the lossless and the iid keep 0.67 rows. The registered capture's loss pattern is unmeasured, so
coverage 0.80 is reachable only with low or bursty loss, and an N_c below 59 (tier not measured) is the expected
outcome under heavy iid-like loss. The thresholds of D7 are not tuned to these outcomes.

Runtime budget (monitoring figure, not a gate): the audit with its planted control completes within 2 minutes per
frequency for up to 10,000 accepted groups when the real audit has at most 100 localisation pairs (one pair = one
failing record x one suspect group; 8 columns x 65,535 candidate values, vectorised over the candidate values), plus
0.45 s for each further pair. The cost outside localisation is linear in the number of groups; the grammar gate (3.10)
runs before localisation and so caps the number of pairs. FEASIBILITY (`runtime.json`, `control.json`): audit 0.65 s
(dev1246, 679 groups, 2 pairs), 1.8 s (Dec-4 merged, 5 pairs), 3.26 s (dev0448, 1319 groups); planted control 28.4 s
(67 pairs, Dec-4 merged), 33.1 s (85 pairs, dev1246), 0.39 to 0.42 s per pair; on a 4-core shared host, one core.

### 6.9 Pre-committed read-out rule RR [PENDING DECISION R3: owner]

Applied mechanically per capture and frequency after the gates; the first line that matches is the result and is
printed as one fixed sentence under the headline. Thresholds are fixed here and may be changed only by a numbered
amendment before the first registered block is analysed.

* RR0 If the frequency is not measured (FB2 or FB3, tier not measured, invalid report): "Role-1 accuracy was not
  measured at <freq> kHz; the policy table for role-1 fill is unchanged and its accuracy is reported as not measured."
  (Protocol section 7 asks that accuracy be reported separately; it does not make fill depend on this audit.)
* RR1 Else if F >= 1 (an adjudicated failure W, U or NF among M8HI groups), or H_g > 2.00 percent (unrounded 0.02), or
  FB4 applies: "Role-1 fill from M8HI groups ships switched off at <freq> kHz (rule RR1, reason: <reason>) until the
  owner amends the rule by a numbered amendment." The reason is the fixed word F_ge_1, Hg_above_2pct or FB4 (the first
  that applies in this order).
* RR2 Else: "The audit does not contradict default-on role-1 fill from M8HI groups at <freq> kHz: F = <F>, H_g = <h> %
  over <n_crc> groups (tier <tier>). This is not a bound-based pass."

The audit can only switch role-1 fill off, never on. RR covers role-1 fill under rule RF; while rf_gate is as_built the
RR sentence is followed by the as_built sentence of 6.5. FEASIBILITY applied to the development rows (derived.json,
r3_rule_options_on_dev_rows): dev0448 RR2 (H_g 1.07 %), dev1246 RR2 (0.86 %), Dec-4 merged RR1 (H_g 2.63 %, F = 0: the
three Uc groups sit beside two M8LO W groups). The options are in section 11, R3.

## 7. FEASIBILITY (development data, not results)

### 7.0 Fixtures

Index of `examples/dec05/m1-capture/results/spec-evidence/role1/` (all ASCII; sha256 and software versions in
`MANIFEST.json`; the prototype that produced them lives in session scratch and is not committed, so the fixtures are the
reference):

| File | Content | Regenerated from |
|---|---|---|
| inputs_<set>.csv | counter, margin8, choice, ks_hex, tail0_hex, tail1_hex, tail2_hex: accepted groups only, cipher tails `du[p][698:714]` (dev0448 1183 rows, dev1246 622, dec4merged 506) | the regression input: stage 2 regenerates 7.1 from these files alone |
| status_<set>.csv | counter, stratum, margin8, status, cluster, repair_col, repair_bytes, repair_gain, crc_valid_repairs, r1_acelp_words, r1_tcx20_words, r1_hq_words | the audit on inputs_<set>.csv; compared exactly (repair_gain after formatting with %.3f) |
| regression.json | per set and stratum counts, bounds, records, grammar, invariance, saturation, exposure, M8LO groups, failing records; rule variants new, masked_dfirst, stage1 | the audit on inputs_<set>.csv |
| control.json | planted control per set (4.1) | the audit on inputs_<set>.csv |
| derived.json, zero_failure.json, dictionary_false_confirm.json | numbers quoted here that are functions of the other fixtures and of the dev sets | the other fixtures |
| loss_sim.json | loss simulation (6.8) | `work/devsets` (gitignored) |
| tierc_summary.json, tierc_power.json, tierc_<set>.csv | codec gate (4.3) | `work/devsets` (gitignored), merged Dec-4 transport, traced decoder |
| causal_vs_batch.json | 1.4 | the replay keys and `work/reflabel/keyed/*/keys.npz` (gitignored) |
| runtime.json | 6.8 | timing run |

DEV runs use the stored file-exact keys of `work/devsets/dev0448.npz` (1183 of 1319 groups accepted) and
`dev1246.npz` (622 of 679); the v1 model was trained on DEV text: in-sample, optimistic. The merged Dec-4 run uses the
ANALYSIS-SPEC 3.4-3.6 replay keys (506 of 552 merged complete groups accepted; out of sample). The Dec-4 replay keys
equal those of the ANALYSIS-SPEC writer's replay in all 552 groups (accepted set, ks of accepted groups, margin8, choice).

### 7.1 Regression table the stage-2 implementation must reproduce (M8HI, section 3 rules)

| Set | accepted | V | D | W | U | Uc | NF | N | audited | n_crc | CRC cov % | N_c | F | F_cons | headline H_c / H_g % | adjudicated A_c / A_g % | D share % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dev0448 | 1163 | 978 | 33 | 0 | 0 | 5 | 0 | 147 | 1016 | 983 | 84.53 | 105 | 0 | 5 | 4.44 / 1.07 | 2.82 / 0.31 | 3.25 |
| dev1246 | 610 | 553 | 23 | 0 | 0 | 1 | 0 | 33 | 577 | 554 | 90.82 | 92 | 0 | 1 | 5.06 / 0.86 | 3.21 / 0.55 | 3.99 |
| Dec-4 merged (jl1edu 220059 + edo 220757, replay keys) | 495 | 290 | 108 | 0 | 0 | 3 | 0 | 94 | 401 | 293 | 59.20 | 78 | 0 | 3 | 7.86 / 2.63 | 3.82 / 1.03 | 26.94 |

x_c = 1, 1, 2 failing clusters; x_c_adj = 0, 0, 0; N_c_adj = 105, 92, 77. Supplementary P_c / P_g (audited coverage): dev0448 4.44 / 1.04
% (87.37 %), dev1246 5.06 / 0.82 % (94.60 %), Dec-4 merged 7.86 / 1.93 % (81.02 %). S-bound (d_lo): 1.01 % (89.88 %),
0.89 % (87.59 %), 2.37 % (65.96 %). Groups per cluster in the CRC population: 9.36, 6.02, 3.76.

M8LO (counts only): dev0448 20 accepted (V 10, W 5 all one text, N 5); dev1246 12 (V 7, D 2, W 1, N 2); Dec-4 merged 11
(V 4, D 3, W 2, N 2). The nine Uc groups are the M8HI neighbours of the eight M8LO W groups, each Uc group in the same
failing record as a W group: five records on dev0448 (all one text, L = 92, nb = 6, 323-group spacing), one on dev1246, two on
Dec-4 merged (counters 44406371-44406373 and 44407019-44407020). The Dec-4 W groups are 44406372 and 44407020. The
stage-1 rows (unmasked id, batch-keyed Dec-4) are superseded; they regenerate as `summary_stage1` in
`regression.json` (dev0448 N_c 209, cluster 1.43 / 2.99 % under the single rounding rule).

### 7.2 CRC detection power

A single-column error (16 error bits) or a two-column error (32 bits) in `ks[12..15]` in a worst-case six-block L = 92
record: the CRC syndrome map has rank 16 for six block patterns and 15 for two (`a1 {0,1}`, `a2 {4,5}`), so the
aliasing probability is 2^-16 or 2^-15 per record per wrong group. The audit measures a decision already made; it is
not a key search and has one CRC trial per record (answering the CRC-16 many-trials concern, R6). The stage-1
review re-derived these ranks independently.

### 7.3 Planted-error control

60 planted per set, seed 20261205, spacing > 4 counters, M8HI groups (fixture `control.json`):

| Set | planted | flagged W/U/NF | ended Uc | left V or D | ended N | d_lo % | S-bound % | unplanted V/D | to W | to Uc | to U | to D | to N |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dev0448 | 60 | 58 | 0 | 0 | 2 | 89.88 | 1.01 | 967 | 0 | 36 | 20 | 33 | 0 |
| dev1246 | 60 | 57 | 0 | 0 | 3 | 87.59 | 0.89 | 527 | 0 | 24 | 20 | 37 | 6 |
| Dec-4 merged | 60 | 46 | 0 | 0 | 14 | 65.96 | 2.37 | 354 | 0 | 28 | 9 | 8 | 31 |

By kind (flagged of planted): dev0448 one_byte 19 of 19, one_column 18 of 19, both_columns 21 of 22; dev1246 12 of 13,
24 of 26, 21 of 21; Dec-4 merged 18 of 21, 17 of 24, 11 of 15. Every planted group that ended W has a repair equal to the
original key (27 of 27, 21 of 21, 20 of 20). Neighbour-became-W is 0 on all three sets (no spurious unique repair). The
collateral "to Uc / to U / to D" are unplanted V or D groups that lost their record to a planted neighbour, which is why Uc
and the adjudicated count exist.

### 7.4 Other checks

* M8 selectivity (R7). Audited M8LO groups: 8 wrong of 34 (dev0448 5 of 15, one text; dev1246 1 of 10; Dec-4 merged 2 of
  9); the wrong ones had M8 0.23 to 1.35; right keys sit at every value from 0.16 to 4.95 (10 right below 2.5, 16 right
  in 2.5-5, none wrong in 2.5-5, too few to bound). In M8HI, 0 adjudicated failures in 1016, 577 and 401 audited groups
  (dev0448, dev1246, Dec-4 merged).
* Cluster saturation (corrected id; cumulative clusters at 12.5, 25, 50, 75, 100 percent of the CRC-population
  groups): dev0448 51, 103, 105, 105, 105 (983 groups, 27.4 minutes); dev1246 30, 61, 89, 90, 92 (554 groups, 13.6
  minutes); Dec-4 merged 16, 29, 54, 69, 78 (293 groups, not saturated). Every cipher-tail instance is distinct (no exact
  ciphertext repeat) but clusters have more than one key; the same text with different keys gives the same solver
  outcome (same M8, same repair), so clusters, not groups, are the independent units. Record start phase (stream index
  mod 3 of the crc_ok records of one cluster): more than one phase for 0 of 108 clusters (dev0448), 86 of 92 (dev1246),
  33 of 78 (Dec-4 merged). The stage-1 review's count of 102 of 105 texts under several alignments used per-group
  offsets inside a record and is not this measure.
* Grammar and invariance: see 3.10 and 3.11. b0 of the crc_ok records is 0x05 or 0x85 for 381 of 423 records on dev0448
  (199 and 182), the rest 0x20-0x25 and 0xa0-0xa5.
* Dictionary false-confirm (A2): top-10 LM runner-up single-column wrong keys in columns 6 and 7 for CRC-verified M8HI
  groups matched a seed at another stream index in 24 of 19,560 keys on dev0448 (24 of 1956 group-column pairs, 1.23 %),
  7 of 11,060 on dev1246 (7 of 1106 pairs, 0.64 %), 1 of 5,800 on Dec-4 merged (1 of 580 pairs, 0.18 %).
* Codec gate (4.3; `tierc_summary.json`, `tierc_power.json`): three sets pooled, M8HI V groups with at least 3 role-1
  words of the family, random wrong values (default_rng(20261206), three draws per group). ACELP, 759 groups: right key 3
  flagged (0.40 %); wrong `ks[13]` 29.43 %, wrong column 6 31.71 %; wrong `ks[11]` 0.75 %, `ks[12]` 0.88 %, `ks[14]`
  0.58 %, `ks[15]` 1.54 %, column 7 1.45 % (not distinguishable from right). TCX20, 825 groups: right 0 flagged; wrong
  `ks[14]` 95.40 %, `ks[11]` 73.82 %, `ks[13]` 69.26 %, `ks[12]` 23.84 %, `ks[15]` 12.89 %. Wrong-key groups found by
  the CRC audit (the W groups, all M8LO): 4 of 7 (group, family) tests flagged (TCX20 3 of 3 on dev0448; ACELP 1 of 1 on
  dev1246, 0 of 3 elsewhere). HQ was not re-measured (stage 1: blind to `ks[14]`, `ks[15]`).
* Role-1 ACELP exposure (T3; role-1 words with mode byte 0x50-0x9f counted from `du`, M8HI groups, by status):
  dev0448 2989 words, 80.67 % in V, 87.69 % in V or D; dev1246 4320 words, 88.59 % and 93.85 %; Dec-4 merged 7263
  words, 58.40 % and 80.47 %. M8LO groups contribute 63 (2.07 % of all role-1 ACELP words), 117 (2.64 %) and 161
  (2.17 %) words, of which 18, 15 and 30 sit in M8LO W groups. A live CRC gate on role-1 fill would have dropped 12.32,
  6.16 and 19.54 percent of the M8HI words (V and D kept) or 19.34, 11.42 and 41.61 percent (V only), and removed 0
  observed adjudicated M8HI failures (not recommended, R8).
* Loss simulation: 6.8.

## 8. Fixed parameters

| Name | Value |
|---|---|
| M8_MIN (M8HI / M8LO split) | 5.0 (the existing `ACCEPT_MARGIN`, read from `scripts/group_text_keys.py` and asserted) |
| Idle | margin8 == +inf |
| Fill block | 16 x 0xBB |
| Header rule | b0 & 0x58 == 0; L = ((b0 & 7) << 4) \| (b1 & 0x0F); L even in 2..92 |
| Record | nb = ceil((L + 4) / 16) blocks; CRC = crc_hqx(R[:L+2], 0xFFFF) XOR 0xFFFF, big-endian |
| Fully inside | 16 (k + 1) <= L + 4 |
| Cluster id | SHA-256 of bytes([R[0] & 0x7F]) + R[1:12]; invariance gate 10 x ids <= 11 x texts, texts = SHA-256 of R[2:L+2] |
| Grammar gate | crc_ok >= 30 and 10 x crc_ok >= 9 x parsed, parsed = crc_ok + crc_fail |
| Precedence | I, V, W, Uc, U, NF, D, N |
| Seed block | fully inside a crc_ok record, >= 8 distinct byte values, not fill; tie: lowest stream index |
| Near-fill | 12 <= number of 0xBB bytes in a 16-byte block <= 15 |
| Repair search | single column, 8 columns x 65535 values; L and nb held fixed; PLAUS = -10.0 nats; W iff exactly one plausible CRC-valid repair |
| Model | `models/kcbs-text-keys-v1.npz`, sha256 a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321 |
| Bound | exact one-sided 95 %, `scipy.stats.beta.ppf(0.95, x+1, n-x)`; headline on F_cons (CRC population V + F_cons) |
| Rounding | printed percentages UP to two decimals, ceil(v x 10000 - 1e-9) / 100; tests unrounded |
| Tier thresholds | N_c 299 and 59; coverage (CRC) 0.80; accepted = 0 gives not measured |
| Unit | per capture and frequency; all nights in one call |
| Time blocks | 30 minutes, anchored at the capture start (earliest manifest block of the frequency), UTC, group time t_complete_ns |
| Planted control | seed 20261205; 60 planted; spacing > 4; minimum 30; M8HI non-idle only |
| Codec gate | ACELP >= 2 flags, TCX20 >= 1 flag, >= 3 words, HQ unused; spacer 4 erased slots; one decoder call per group; withdrawal when n >= 100 and 50 k > n per family |
| RR | F >= 1 or H_g > 2.00 % (0.02) or FB4 switches role-1 fill off; thresholds fixed until a numbered amendment |
| Shuffled-key test seed | 20261205 |
| Runtime budget | 2 minutes per frequency per 10,000 accepted groups with at most 100 localisation pairs, plus 0.45 s per further pair (monitoring only) |

## 9. Open questions (owner, and Mythos where marked)

Each question is answered by the revision where marked; the open ones are R-entries in section 11 with the
recommendation applied in the text.

* Q1 Headline unit. Applied: cluster level on the corrected id, group level beside it (6.2, section 5). Cost of cluster
  level: the bound is looser (dev 4.44 to 5.06 % on F_cons versus 0.86 to 1.07 % at group level) and N_c >= 299 is
  unreachable on a carousel of 78 to 105 texts, so the bounded tier may never be reached and the best honest wording is
  "partial". Cost of group level: it counts 3.76 to 9.36 groups of one text as independent and overstates the evidence
  by that factor. Recommendation: keep cluster level and do not lower the tier thresholds [PENDING DECISION R1: both].
  Whether a longer capture brings new texts is unmeasured; T10 measures it.
* Q2 Ceiling for default-on role-1 fill. Applied: the pre-committed rule RR (6.9) instead of "none" [PENDING DECISION
  R3: owner]. A ceiling at zero failures needs 149 groups for 2 % and 299 for 1 %; at cluster level those numbers of
  distinct texts are probably unreachable.
* Q3 M8 >= 5.0 versus lower. Keep 5.0 [PENDING DECISION R7: owner]. Cost: 1.70 % (dev0448), 1.93 % (dev1246), 2.18 %
  (Dec-4 merged) of accepted groups are M8LO and lose role-1 use under rule RF. At M8 < 5 the audit finds 8 wrong of 34
  audited and right keys exist at 2.5-5 (16 right, 0 wrong, too few to bound). Lowering to 2.5 would need 299 clusters
  in that band to bound.
* Q4 (Mythos) Is a single CRC-16 trial per record acceptable given the earlier caution about CRC-16 confirming keys under
  many trials? The audit measures one decision, no search; worst case 2^-15 per record per wrong group, planted control
  0 of 180 passes, dictionary mechanism 0.18 to 1.23 % conditional on a wrong key, and the pre-fixed grammar gate (3.10)
  now stops a collapsing record grammar from being read either way [PENDING DECISION R6: Mythos]. Cost of refusing: none
  for role-1 use (nothing else gives a bound); the report would be descriptive only.
* Q5 (owner and Mythos) Role-0 escape. Rewritten. Stage 1 reported group 44406886 (Dec-4 edo 220757 and the merged
  pair) as a probable role-0 key error (NF, wrong `ks[0..1]`). It is the history artefact of the batch audit that
  ANALYSIS-SPEC 3.6 replaces: under the isolated per-candidate audit the replay keeps another candidate for that
  group, its key is the one in which the group is status D (margin8 16.33, choice 0), its phase-1 block is exactly fill
  and its phase-2 block starts with a valid header (bytes 0x05 0x4c, L = 92; 1.4, `causal_vs_batch.json`, status_dec4merged.csv). So the stage-1 reading (an out-of-sample escape against the 0 in
  1,782 of protocol section 7) is withdrawn; the explanation of the reflabel misfit on that recording by this group is
  not re-examined here. The open question is whether the protocol section 7 figure (0 errors in 1,782 labelled on
  sealed TEST, bound about 0.17 %, "history-free") was measured with the history-carrying harness or with the isolated
  per-candidate audit, because the two are different decision functions [PENDING DECISION R4: both]. A related free
  by-product: a CRC-valid record certifies all 16 key bytes including `ks[0..10]`, so the V count is also a count of
  role-0 keys with a CRC witness [PENDING DECISION R11: owner].
* Q6 Live CRC gating of role-1 fill inside the replay. Not recommended [PENDING DECISION R8: owner]: it would drop
  6.16 to 19.54 percent of the M8HI role-1 ACELP words if V and D groups are kept, 11.42 to 41.61 percent if only V
  groups are kept (7.4), it needs later data units that the causal path does not have, and it would have removed 0
  observed adjudicated M8HI failures. Cost of declining: none.
* Q7 Optional reflabel run (Tier D) if streams are up. Recommendation: no new work; weakest source and covers
  `ks[11], ks[12]` only [PENDING DECISION R9: owner].
* Q8 Grammar drift on a new capture. Answered by 3.10: a changed record grammar that makes crc_ok fall below 90 percent
  of parsed records, or below 30 records, gives grammar-unverified and no failure count; the numbers are in R10.

## 10. Hygiene and non-claims

* Unverified: premise P1 (text-key bytes `ks[11..15]` mask role-1 j0..j4) on the registered capture (evidence on
  development data only: codec-gate rates, Tier D for `ks[11], ks[12]`; 4.3 fixes the withdrawal threshold in advance);
  the header grammar (inferred from data, consistent with the solver's header prior) on the registered capture;
  independence of clusters and the function-of-text assumption (the same text appears under several stream phases on
  dev1246 and Dec-4); the registered capture's coverage, loss pattern and number of distinct texts; DEV is in-sample for
  the v1 model; TCX and HQ gate power was measured on the development sets only (HQ not re-measured in this revision);
  per-byte codec harm is taken from the A1 document; the idle rule (3.9) and the shuffled-key test (4.2) were not run on
  data in this revision; the stage-1 per-recording Dec-4 rows were dropped, not re-run; the claim that the sealed-TEST
  bound of protocol section 7 transfers to the isolated audit (R4).
* The audit certifies the 16-byte key of audited groups, and only V groups carry a CRC witness. It says nothing about
  `ks[16..42]`, the copied j5..j10, the audio, or the unaudited N groups, which are exactly the groups a wrong key can
  hide in (a wrong key in a fill or header block can stop a record from parsing); coverage and the S-bound are printed
  for that reason.
* No raw audio, no change to listener v3, `scripts/group_text_keys.py` or `models/`; stage 2 adds files under
  `examples/dec05/m1-capture/` only.

## 11. Pending decisions

Each row is applied in the text with the recommended option and marked [PENDING DECISION <id>: who]. "Who" is the
person whose answer is needed: owner, Mythos, or both. Mythos answers are folded in by the orchestrator.

| Id | Who | Question | Recommendation (applied) | Cost of each option |
|---|---|---|---|---|
| R1 | both | Tier thresholds and the level of the headline unit: keep N_c 299 and 59 with coverage 0.80 at cluster level, lower the bounded threshold by a numbered amendment, or tier on group counts | Keep cluster level and the thresholds (option K below). Ask whether a different night carries different texts (T10 measures it) | Option table below |
| R2 | Mythos | May the dictionary confirm D enter the headline, or only the CRC-only count V + F_cons | No: D stays supplementary with its share beside every bound | With D the Dec-4 merged group bound falls from 2.63 % to 1.93 % while D is 26.94 % of audited groups with a false-confirm mechanism of 0.18 to 1.23 % conditional on a wrong key; dev0448 and dev1246 change by 0.03 and 0.04 points (1.07 to 1.04, 0.86 to 0.82) |
| R3 | owner | Decision rule for default-on role-1 fill: no rule, RR on the conservative group bound, RR on the adjudicated bound, or a positive acceptance at 1 % | RR as written in 6.9 (F >= 1 or H_g > 2.00 percent switches role-1 fill off; the audit can only switch off) | (a) No rule (stage 1): the read-out stays post hoc. (b) RR on H_g <= 2.00 %: dev rows RR2, RR2, RR1 (Dec-4 merged 2.63 %: three Uc groups beside two M8LO W groups). (c) RR on A_g <= 2.00 %: all three RR2 (0.31, 0.55, 1.03 %) but relies on the language model for Uc. (d) Positive acceptance H_g <= 1.00 %: needs 299 groups at zero failures; dev1246 only (0.86 %), dev0448 1.07 % fails |
| R4 | both | Does the sealed-TEST bound of protocol section 7 (0 errors in 1,782 labelled, about 0.17 %, "history-free") transfer to the isolated per-candidate audit, or was it measured with the history-carrying harness | Do not transfer: quote it only as "measured with the batch harness" until a labelled re-run with the isolated audit is made by whoever holds the sealed data | Re-run cost: one pass of the sealed TEST labels through the isolated audit (not done here; sealed data are not touched by this spec). Without it the Dec-4 evidence is one group (44406886) whose status depends on the harness |
| R5 | owner | Is rule RF (role-1 use only where accepted and margin8 >= 5.0) a conformance requirement of M1, and who changes `keyed_listen.py`, the scheduler and ANALYSIS-SPEC S1 accounting | Yes: protocol section 7 already requires it, so conformance is not an amendment. Owner of the change: the orchestrator (stage 2). Until done the report prints the as_built sentence | Doing it: M8LO groups (1.70 to 2.18 percent of accepted groups on the development rows) lose role-1 fill. Not doing it: role-1 words from M8LO groups (2.07 to 2.64 percent of ACELP role-1 words) stay outside every bound and 8 of 34 audited M8LO keys are wrong |
| R6 | Mythos | Is a single CRC-16 trial per record acceptable evidence (no key search, worst case 2^-15 per record per wrong group) | Yes, with the grammar gate 3.10 and the planted control as written | Refusing: the report is descriptive only; nothing else gives a bound |
| R7 | owner | Keep M8_MIN = 5.0 or lower it | Keep 5.0 | Lowering to 2.5 returns 16 audited right keys and 0 wrong in 2.5-5 but needs 299 clusters in that band to bound; M8LO is 1.70 to 2.18 percent of accepted groups |
| R8 | owner | Live CRC gating of role-1 fill inside the replay | No | Gating drops 6.16 to 19.54 percent (V and D kept) or 11.42 to 41.61 percent (V only) of M8HI role-1 words, needs later units, removed 0 observed adjudicated failures |
| R9 | owner | Run the optional Tier D reference labels | No new work | Weakest source: covers `ks[11], ks[12]` only, 2.6 percent failure rate on Dec-4 labels |
| R10 | owner | The pre-fixed gate numbers: grammar gate (90 percent of parsed, at least 30 crc_ok), cluster-invariance gate (ratio at most 1.10), Tier C withdrawal (above 2.0 percent among V groups, n >= 100) | Keep as written | Development values: crc_ok share 98.42 to 99.59 % (124 to 423 records), ids/texts 1.01, 1.00, 1.00, Tier C false alarm 0.40 % pooled (1.12 % on dev0448 alone). Tighter limits risk withdrawing on noise at small n (false-withdrawal probability 0.78 % at n = 100 for a true 0.4 %); looser limits risk reading a collapse as keys |
| R11 | owner | May the V count be reported as a count of CRC-witnessed role-0 keys too (a CRC-valid record certifies `ks[0..10]`) | Report the count in T9, no change of protocol claim | None beyond reading the line |

R1 options on the three development rows (derived.json, r1_options_tier_per_row; zero-failure floor from section 5):

| Option | Level | Bounded | Partial | Tier of dev0448 / dev1246 / Dec-4 merged | Zero-failure floor | Cost |
|---|---|---|---|---|---|---|
| K keep (recommended) | cluster | N_c >= 299 and coverage >= 0.80 | 59 <= N_c <= 298 | partial / partial / partial | 2.82 % (105 texts), 3.21 % (92), 3.77 % (78) | Bounded is unreachable on a carousel of 78 to 105 texts; the best honest wording is partial |
| L lower by numbered amendment | cluster | N_c >= 99 and coverage >= 0.80 | 59 <= N_c <= 98 | bounded / partial / partial | 2.99 % at 99 texts | Chosen after seeing 105, 92 and 78 texts, so post hoc; a "bounded" claim of about 3 % that two of three rows still miss |
| G group-level tiers | group | n_crc >= 299 and coverage >= 0.80 | 59 <= n_crc <= 298 | bounded / bounded / partial | 1.00 % at 299 groups | Counts 3.76 to 9.36 groups of one text as independent; overstates the evidence by that factor (stage-1 review) |
