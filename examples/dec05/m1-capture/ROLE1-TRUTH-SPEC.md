# ROLE1-TRUTH-SPEC: truth for role-1 key bytes 12-15

Status: SPEC, stage 1, written before any registered capture data exists. To be frozen with the other M1
pieces. Stage 2 implements it as `examples/dec05/m1-capture/role1_audit.py` plus tests; this document is the
contract and the implementation may not choose anything this document fixes.

It instantiates protocol section 7 (`docs/M1-protocol-2026-12-05.md`: "M1 reports their accuracy
separately, and requires the full eight-column margin wherever role-1 bytes are used") and the open row of
the capture plan section 5 (`docs/M1-capture-plan-2026-12-05.md`: "truth for role-1 key bytes 12-15:
open question"). It changes no word of either.

Every number in sections 1 and 7 marked FEASIBILITY comes from cheap checks on development data. They show
that the method runs and what to expect. They are not results and may not be cited as evidence about the
registered capture (rule W7). Scratch evidence: `/tmp/claude-0/s/620788846405/scratchpad/role1truth/evidence.txt`.

## 0. Decisions in one table

| # | Decision | Fixed value |
|---|---|---|
| D1 | Primary truth source | A1: CRC-16 of text records re-assembled from the keys as used (section 3). Reference-free, independent of the solver language model and of the codec. |
| D2 | Secondary sources | A2 dictionary confirm (weak, in the headline with a disclosed mechanism), B near-fill refutation (in the headline as failure). |
| D3 | Diagnostics, never in a bound | Tier C codec syntax gate on role-1 words, optional Tier D reference labels, the margin itself. |
| D4 | Rejected as truth | Two-receiver agreement, key-schedule structure, consecutive-group continuity, UTF-16 validity, near-match of blocks. |
| D5 | What is audited | The accepted groups with M8 >= 5.0 (stratum S5), per frequency, keys exactly as the causal replay used them. S0 (M8 < 5.0) is reported and never carries a claim. |
| D6 | Headline | One-sided exact Clopper-Pearson 95 % upper bound on the fraction of failing carousel texts (cluster level), adjudicated failure count, with the conservative count beside it. Group-level bounds always printed beside it. |
| D7 | Wording tiers | by audited clusters N_c and coverage: bounded (N_c >= 299 and coverage >= 0.80), partial (59 <= N_c <= 298, or N_c >= 299 with coverage < 0.80), not measured on this capture (N_c < 59). |
| D8 | Controls | Planted-error control (seed 20261205, 60 planted per frequency) is part of the report. Any planted group left V or D invalidates the audit. |
| D9 | No numeric ceiling | The report does not decide whether role-1 fill is default-on. See open question Q2. |
| D10 | Honest fallback | Section 6.6, three fixed statements. |

Finding that shapes D6: the distinct carousel texts saturate. On dev0448 the audited S5 groups reach 206 of
their 209 clusters in the first half of the groups; dev1246 reaches 173 of 173 by 75 percent. So on a fixed
carousel N_c stops growing with airtime and a zero-failure cluster bound cannot go below about 1.4 percent
(209 clusters) however long the capture runs. FEASIBILITY, section 7.4.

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

### 1.2 What the existing gates see

* Acceptance (frozen, `scripts/group_text_keys.py`): role-0 EVS audit clean AND M05 >= 5.0 AND three phases
  present (or idle provenance). M05 = `margin_bytes0_11` = minimum over columns 0-5. M8 = `margin` = minimum over
  all eight columns, saved by the solver in `keys.npz`. M8 <= M05 always.
* Bytes 12-15 are covered by neither M05 nor the role-0 EVS audit (which unmasks `ks[0..10]` only). Protocol
  section 7 therefore requires M8 >= 5.0 wherever role-1 bytes are used: role-1 fill, the optional TCX20
  committer, role-1 pseudo-hidden truth. This spec defines stratum S5 = accepted AND M8 >= 5.0 and S0 = accepted
  AND M8 < 5.0 (idle-provenance groups have M8 = infinity and are handled by rule 3.9).
* The solver's score never evaluates the record CRC: the CRC columns are scored with a flat 1/65536 mixture term and
  `crc16` is called only by the idle-message check (by grep of the file). That is why a CRC audit of its output is
  not circular.

### 1.3 Where role-1 bytes 12-15 are used in M1

* `scripts/keyed_listen.py`, role-1 ACELP fill (mode byte 0x50-0x9f): j0..j4 exact from `ks[11..15]`, j5..j10
  copied from the preceding role-0 word. This is the default use.
* Optional TCX20 role-1 `j5..j8` committer: off by default (protocol section 5).
* Role-1 pseudo-hidden truth (protocol section 7).
* Harm of a wrong byte, from the A1 byte-sensitivity table (`examples/nov30/byte-sensitivity/results.md`; taken
  from that document, not re-derived here): ACELP is hurt chiefly by j2 = `ks[13]` (harm 45-57; j1, j3, j4 cost
  2-7); TCX20 needs j2-j4 exact (22-32), j1 cheap; HQ needs j1 (61), j2-j4 27-33.

### 1.4 Causal keys

The replay at delay D is causal: the solver sees the previous unit only, never the next. Its keys can differ
from the file-exact (batch) keys in `ks[14]`. FEASIBILITY on the five Dec-4 recordings (693 causal-accepted
groups): the two key sets differed in 2 groups (counter 44407189, column 7, bytes 14 and 15; counter 44406372, byte 14), in one
the causal key is the wrong one and in the other the file-exact key is. Accepted sets differed in 2 groups. So the
audit input is always the keys as used (rule 3.1), never a re-solve.

## 2. Source inventory

"Needs" is the number of audited carousel-text clusters (N_c) for a zero-failure one-sided 95 % bound: 59 -> 5 %,
99 -> 3 %, 149 -> 2 %, 299 -> 1 %, 598 -> 0.5 %.

| Src | Measurement | Can prove | Cannot prove | Needs | False-pass risk | Role |
|---|---|---|---|---|---|---|
| A1 record CRC | Re-assemble fill-delimited records from keyed tails; CRC-16 of header+text equals the CRC field | The full 16-byte key of every group with a block fully inside a CRC-valid record (any one block pins all 16 bytes, so bytes 12-15) | Groups in no complete record (N). Anything about `ks[16..42]`, role-1 payload bytes j5..j10, audio | N_c >= 299 for 1 % | A wrong key passes only if the CRC aliases. Rank analysis: <= 2^-15 per record per wrong group (rank 15 for two block patterns, 16 otherwise; section 7.2). Planted control: 0 of 120 stayed V or D | Primary (V) |
| A2 dictionary | One of the group's three plain blocks equals (16 bytes) a seed block taken from a CRC-valid record elsewhere (>= 8 distinct byte values, not fill) | The key of that group, weakly | A block whose true text differs from the seed (digits mutate) | as A1 | A wrong key passes only if the solver's LM-plausible wrong text equals a known seed block. FEASIBILITY: 0.6-1.2 percent of (group, column) cases for top-10 LM runner-up wrong keys (section 7.4). Disclosed mechanism, not zero | Confirm, in headline; V-only bound printed beside |
| B near-fill | A block with 12-15 of its 16 bytes equal to 0xBB | Refutes: a fill block never carries 12-15 fill bytes with the rest wrong | Cannot confirm anything. Exact fill (16 of 16) is common and weak, not used | n/a | Natural false alarm none seen on dev (zero in V groups) | Failure (NF) |
| C codec gate | Traced EVS decoder on role-1 words unmasked with `ks[11..15]`, flags bfi or BER_detect | Refutes some errors: ACELP `ks[13]` (33 % of groups at >= 2 flags), TCX20 `ks[14]` strongly and `ks[11..13]` partly | Nothing sees ACELP `ks[11]`, `ks[12]`, `ks[14]`, `ks[15]`; TCX20 `ks[15]` barely; HQ sees none of `ks[14]`, `ks[15]` | n/a (refute only) | n/a (never confirms) | Diagnostic only (section 4) |
| D reference labels | `examples/dec05/reflabel` labels where an aligned reference stream exists | Agreement of `ks[11], ks[12]` only | `ks[13..15]`. Has its own failure rate (2.6 % on Dec-4 labels) | many | high | Optional diagnostic, never in a bound |
| M8 margin | Solver internal score gap | Nothing (it is the decision under test) | Everything | n/a | n/a | The gate, defines S5 |
| rejected | Two-receiver agreement | nothing: both receivers hold identical data units (merge dropped 0 conflicting units on Dec-4) | | | | not evidence |
| rejected | Key-schedule structure, consecutive-group continuity, UTF-16 validity, near-match | none holds a sound refutation or confirmation: near-match of 12 of 16 equal bytes between non-identical blocks is common because bulletin digits mutate | | | | not used |

Reference-free test with real power: yes, A1 (with A2 and B as supplements). It is specified in full in
section 3. The codec gate has partial refutation power only and is never a truth source.

## 3. The audit (normative)

### 3.1 Inputs

Per frequency, one call over the whole capture at that frequency, with exactly the objects the causal replay
used:

* `counters` (G,) int64 sorted; `du` (G, 3, 716) uint8: the three data units as passed to the solver (first copy
  of each (counter, phase) wins; the merged transport if receivers were merged; never re-merged or re-ordered by
  the audit); `present` (G, 3) bool.
* `ks` (G, 16) uint8: the key the replay used for each group; `accepted` (G,) bool as the replay applied it;
  `margin` (G,) float64 = M8; `margin_bytes0_11` (G,) = M05; `provenance` (G,) str ('text' or 'idle').
* The frozen `models/kcbs-text-keys-v1.npz` (sha256
  `a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321`), used only by the localisation
  diagnostic 3.7.
* The causal replay therefore must save M8 and M05 per group next to `ks` and `accepted`. If the replay does
  not provide M8, the audit does not run and the report says "audit not available" (fallback FB2).

### 3.2 Block table

For every accepted group c and phase p: `blk[3c+p] = bytes(du[c][p][698:714] XOR ks[c])` (16 bytes). Unaccepted
or absent groups have no entry.

### 3.3 Records

F = 16 bytes of 0xBB (fill). Scan stream indices s in ascending order. A record starts at s+1 when `blk[s] == F`
and `blk[s+1]` exists and is not F. Header bytes (b0, b1) = first two bytes of `blk[s+1]`:

* skip if `b0 & 0x58 != 0`;
* L = ((b0 & 7) << 4) | (b1 & 0x0F); skip unless 2 <= L <= 92 and L is even;
* nb = ceil((L + 4) / 16) blocks `blk[s+1] .. blk[s+nb]`; the record bytes R are their concatenation;
* state `incomplete` if any of the nb blocks is missing; else CRC = `binascii.crc_hqx(R[:L+2], 0xFFFF) XOR 0xFFFF`;
  state `crc_ok` iff R[L+2:L+4] equals CRC big-endian, else `crc_fail`.
* Cluster id of a record = SHA-256 of `R[:12]` (the first 12 bytes of the concatenated blocks). The same carousel
  text always has the same cluster id; the solver's outcome on a group is a function of its plaintext (its score
  never sees the key), so failures repeat with the text. FEASIBILITY: five dev0448 failures at 323-group spacing
  are one text (section 7.4).

A block is "fully inside" a record iff 16 (k + 1) <= L + 4 for its index k in the record (so every byte of it is
header, text or CRC and is covered by the CRC).

### 3.4 Statuses (one per accepted, non-idle group; precedence top to bottom)

1. V: some block of the group is fully inside a `crc_ok` record. Cluster = cluster of the lowest-stream-index such
   record. (For W, U and Uc the cluster is that of the lowest-stream-index failing record in which the status was
   established: for W the record that gave the unique repair, for U and Uc the first failing record containing it.)
2. W: the group is a suspect (3.5) and, for some failing record containing it, has a unique plausible repair of that record (3.7). Failure.
3. Uc: a suspect, not W, with a fully inside block in some failing record in which another suspect has a unique
   plausible repair of that record. Cleared by attribution: counted in the conservative
   failure count only.
4. U: a suspect, not W, not Uc. Failure (unresolved).
5. D: none of 1-4; one of its three blocks equals (16 bytes) a seed block at a different stream index. Seeds: blocks
   fully inside `crc_ok` records, >= 8 distinct byte values, not F. Cluster = cluster of the seed with the
   lowest stream index.
6. NF: not V and not suspect and not D, and one of its three blocks has 12-15 bytes equal to 0xBB. Failure,
   cluster id 'nf' + counter. A D group that has a near-fill block is NF, not D (B refutes A2). If a V group has a
   near-fill block the group stays V and is listed under "anomalies" (expected: none).
7. N: none of the above. Not audited.
8. I: provenance 'idle'. Reported and excluded from every count (see 3.9).

Audited = V + W + Uc + U + D + NF. Coverage = audited / accepted.

### 3.5 Suspects

For each `crc_fail` record, every accepted non-V group owning a block of the record (fully inside or the
partial last block) is a suspect of that record. D groups are suspects (they are not exempt).

### 3.6 Counts

* Failures, adjudicated: F = W + U + NF. Failures, conservative: F_cons = W + U + Uc + NF.
* Cluster counts: N_c = distinct cluster ids over audited groups; x_c = distinct cluster ids over failing
  groups (adjudicated), x_c_cons over conservative failing groups.
* V-only sensitivity: n = V + F (adjudicated failures), clusters = clusters of V and failing groups.

### 3.7 Localisation and attribution (diagnostic; decides W vs U/Uc only)

For a suspect g of failing record R, for each column col in 0..7 and each 16-bit value key16 != the current one,
form the key `ks'` equal to `ks[g]` with bytes (2 col, 2 col + 1) replaced by the little-endian key16; recompute
g's blocks that lie in R; the repair is CRC-valid iff R recomputed has a matching CRC. Plausibility gain of a repair =
sum over the group's three phases of `lp[u_p XOR key16] - lp[u_p XOR cur16]`, where u_p = little-endian 16-bit unit
of the cipher tail column and lp = `TextModel.lp_unit0` for column 0 and `TextModel.lp_unit` for columns 1-7
(the frozen model). Plausible iff gain >= PLAUS = -10.0 nats. g is W iff exactly one CRC-valid repair is plausible;
the localisation is that repair's column and changed bytes. About 8 CRC-valid repairs exist for any suspect by
chance (8 of 524,280; FEASIBILITY), so plausibility and uniqueness do the work. It decides W versus U versus Uc. Uc is the
only status that lowers the adjudicated failure count without a CRC-valid record of its own, which is why F_cons is
always printed and why the planted control reports false clears (planted groups ending Uc).

### 3.8 Output

`role1_truth.json` per frequency: input sha256s, model sha256, parameter table (section 8), counts per status in
S5 and S0, F, F_cons, N_c, x_c, x_c_cons, the four bounds of section 5, coverage, per-group status table (counter,
status, cluster, M8, localisation), anomalies list, near-fill list, and the control results of section 4.

### 3.9 Idle provenance

An idle group's key came from an exact match to the fixed idle message plus CRC (a verified key by another route).
It is status I, listed, excluded from audited, accepted-in-S5 and every bound. The audit never uses provenance as
evidence for any other group.

## 4. Controls and diagnostics

### 4.1 Planted-error control (mandatory, per frequency)

Copy the keys; with `rng = numpy.random.default_rng(20261205)`:

1. S = list of S5 accepted group indices in ascending order; `order = rng.permutation(S)`.
2. Walk `order`; keep a group iff its counter differs by more than 4 from every group already kept; stop at 60 kept
   (if fewer than 30 can be kept, the control is "incomplete" and fallback FB3 applies).
3. For each kept group in kept order draw `t = rng.integers(0, 3)`: 0 one_byte: j = 12 + `rng.integers(0, 4)`,
   replace `ks[j]` by `rng.integers(0, 256)` redrawn until different; 1 one_column: col = 6 + `rng.integers(0, 2)`,
   replace both bytes (2 col, 2 col + 1), each redrawn until different; 2 both_columns: replace `ks[12..15]`, each
   redrawn until different.
4. Re-run the whole audit on the modified keys. Report per kind: planted, flagged (status W, U or NF), stayed V or D
   (false pass), became N (blind), became Uc (false clear), plus the number of unplanted V/D groups that changed to a
   failing status or N (collateral).
5. d_hat = flagged / planted; d_lo = Clopper-Pearson one-sided 95 % lower bound (`scipy.stats.beta.ppf(0.05, k,
   n - k + 1)`, 0 if k = 0).
6. Control failure: any planted group left V or D. Then the audit is invalid on this capture (FB3) and no bound is
   published.

FEASIBILITY (section 7.3): 115 of 120 planted flagged, 0 left V or D, 0 became Uc, 5 became N (blind); d_lo =
0.9144.

### 4.2 Shuffled-key unit test (not part of the capture report)

Swap `ks` between random pairs of accepted dev groups (seed 20261205); expect zero V and zero D among swapped
groups. Part of the stage-2 test suite.

### 4.3 Tier C codec gate (diagnostic, never in a bound)

For each S5 accepted group (any status) and each family, build the slot stream exactly as `keyed_listen.py`
does (role 0 exact words; role-1 words of the family unmasked with `ks[11..15]` and j5..j10 copied from the
preceding role-0 word; roles 2 and 3 and other-family role-1 words erased; four erased spacer slots between
groups), decode with `work/evs_traced/EVS_dec_traced` through `group_key_audit.decode_trace`, flag a kept frame
when bfi or BER_detect is nonzero. A group is codec-flagged iff: ACELP (mode 0x50-0x9f) >= 2 flagged role-1
frames and >= 3 ACELP role-1 words; TCX20 (0xfc-0xff) >= 1 flagged frame and >= 3 TCX20 role-1 words. HQ
(0xf8-0xfa) is not used (it sees none of `ks[14], ks[15]`). Report per family: groups tested, codec-flagged among
V, among D, among W/U/NF, among N. The rate among V is the false-alarm rate; flagged-among-N is the only new
information it gives about unaudited groups.

### 4.4 Tier D reference labels (optional)

Only if a reference stream is aligned for the capture (`examples/dec05/reflabel`, run exactly as its README states):
report agree and disagree counts for `ks[11], ks[12]` per frequency. No bound, no wording beyond the counts.

## 5. Statistics

* Exact one-sided 95 % upper bound u(x, n) = 1 if x >= n else `scipy.stats.beta.ppf(0.95, x + 1, n - x)`.
* Four bounds per frequency in S5: group level u(F, audited) and u(F_cons, audited); cluster level u(x_c, N_c)
  and u(x_c_cons, N_c). Headline = cluster level, adjudicated.
* V-only: the same two cluster and group bounds with n = V + F.
* S-bound (supplementary, coverage-free): `u(F, accepted_S5) / d_lo`, d_lo from 4.1 with failures counted as in
  F; joint confidence >= 90 % (two 95 % one-sided pieces). It covers wrong keys of the planted kinds that fell
  into N, and it is group level.
* Units and rounding: counts as integers; percentages = 100 x bound, rounded UP to two decimals (one decimal when
  >= 10 percent); coverage = audited / accepted rounded to one decimal; bounds are never pooled across
  frequencies, sessions or captures.
* Zero-failure table: N_c = 59, 99, 149, 299, 598 give 4.95, 2.98, 1.99, 1.00, 0.50 percent.
* The cluster unit assumes clusters are independent and that failures are a function of the text. Neither is
  proven (section 10).

## 6. The published report

### 6.1 Population

Per frequency (kHz), per stratum S5 and S0, from section 3 counts. Idle groups are listed apart. Dev data never
appear in this report except in the fixed-label feasibility sentence of rule W7.

### 6.2 Table R1 (fields, every frequency, S5 and S0)

accepted; V; D; W; U; Uc; NF; N; I; audited; coverage; F; F_cons; N_c; x_c; x_c_cons; group bounds (2); cluster
bounds (2); V-only bounds (2); S-bound; tier (6.4).

### 6.3 Companions (all required)

* R2 Localisation: for each W, the column and changed bytes; a histogram over bytes 0..15; NF near-fill list with
  the differing byte positions (a near-fill failure whose differing bytes lie in columns 0-5 is also listed as
  "role-0 key suspect").
* R3 Exposure: from the replay's own use list, the role-1 ACELP fill words (and committer words if on) by group
  status; share of used role-1 words in V or D groups.
* R4 Representativeness: audited versus not audited among accepted S5, by time block (30 min), M8 band
  [5,10), [10,20), [20, inf), and phases present; counts only, no test.
* R5 Causal versus file-exact diff: if both key sets exist, the groups where `ks[11..15]` differ and the status of each.
* R6 Planted-error control (4.1) and shuffled-key unit-test status.
* R7 Tier C table (4.3); Tier D (4.4) if run.
* R8 Music-programme subset: R1 restricted to groups whose three phases lie inside the music windows registered
  in plan section 3; tier wording applies to the subset on its own N_c.
* R9 Anomalies, conflicts, records table (`crc_ok`, `crc_fail`, `incomplete`), parameter table, input hashes.

### 6.4 Tiers

Evaluated on stratum S5, per frequency, and separately for the music subset (R8).

* Bounded: N_c >= 299 and coverage >= 0.80.
* Partial: 59 <= N_c <= 298, or N_c >= 299 with coverage < 0.80.
* Not measured on this capture: N_c < 59, or planted control failure (FB3), or inputs missing (FB2).

The tier names the wording permitted; it does not decide a pass.

### 6.5 Required headline sentence (fill the fields; do not rephrase the limits)

"Role-1 key bytes 12-15, <freq> kHz, capture <id>: of <n_acc> accepted groups with M8 >= 5.0, <n_aud> (<cov> %)
were audited against CRC-checked text records and <F> failed (<F_cons> if every co-suspect of a failing record is
counted). One-sided 95 % upper bound on the failing fraction of carousel texts: <u_c> % over <N_c> texts (group
level <u_g> %). Tier: <bounded|partial>. This certifies the 16-byte key of audited groups, which contains bytes
12-15. It does not certify unaudited groups, the M8 < 5.0 stratum, the hidden role-1 bytes or audio quality."

### 6.6 Fallback statements (fixed text, used verbatim)

* FB1 (F > 0): "The audit found <F> failing group(s) in <x_c> text(s) at <freq> kHz. The bound above is the
  statement; no reading of it as error-free is permitted."
* FB2 (tier not measured, or M8 not saved, or no complete record): "Role-1 key bytes 12-15 were not measured on
  this capture at <freq> kHz. The only protection applied was the full eight-column margin M8 >= 5.0, which is a
  filter and not a measurement. Any claim about role-1 accuracy rests on development data only and cannot bound
  this capture."
* FB3 (planted control failed or incomplete): "The audit failed its own planted-error control at <freq> kHz
  (<k> of <n>); its output is withheld and role-1 key bytes 12-15 were not measured on this capture."

### 6.7 Wording rules

* W1 "verified" only as the exact status V and only as "CRC-verified groups, <count>". Never for a population.
* W2 Forbidden for populations: accurate, exact, error-free, zero errors, correct keys, guaranteed, proved.
* W3 Every bound is accompanied by N_c, coverage and the tier.
* W4 No pooling across frequencies, sessions, captures or strata; no extrapolation from audited to unaudited groups
  or from S5 to S0 or to other frequencies.
* W5 The margin and the two-receiver agreement are never called independent evidence.
* W6 The conservative count is always printed when it differs from the adjudicated count.
* W7 Development numbers (section 7) may only appear in a sentence that begins "Feasibility on development data
  (not evidence for this capture):".
* W8 The report never states a ceiling, a pass, or "default-on is supported". That is the owner's decision.

## 7. FEASIBILITY (development data, not results)

Reference prototype in scratch, not committed (`final5.py`, `control5.py`, `causal.py`, `e3.py`, `e3c.py`,
`kernel.py`, `dfp.py`). All numbers reproduce from `/tmp/claude-0/s/620788846405/scratchpad/role1truth/evidence.txt`.
DEV runs use the stored file-exact keys of `work/devsets/dev0448.npz` and `dev1246.npz` (the v1 model was trained
on DEV text: in-sample, optimistic). Dec-4 runs use causal keys (out of sample).

### 7.1 Regression table the stage-2 implementation must reproduce (S5, section 3 rules)

| Set | accepted | V | D | W | U | Uc | NF | N | audited | coverage | N_c | F | F_cons | cluster bound (adj / cons) | group bound (adj / cons) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dev0448 | 1163 | 978 | 33 | 0 | 0 | 5 | 0 | 147 | 1016 | 0.874 | 209 | 0 | 5 | 1.42 / 2.98 % | 0.29 / 1.03 % |
| dev1246 | 610 | 553 | 23 | 0 | 0 | 1 | 0 | 33 | 577 | 0.946 | 173 | 0 | 1 | 1.72 / 2.71 % | 0.52 / 0.82 % |
| Dec-4 merged (jl1edu 220059 + edo 220757, causal) | 495 | 290 | 107 | 0 | 0 | 3 | 1 | 94 | 401 | 0.810 | 101 | 1 | 4 | 4.61 / 7.50 % | 1.18 / 2.27 % |

V-only adjudicated: dev0448 n 978, 209 clusters, 1.42 % cluster and 0.31 % group; dev1246 n 553, 173 clusters,
1.72 % and 0.54 %; Dec-4 merged n 291, 100 clusters, 4.66 % and 1.62 %. S-bound (d_lo 0.9144): 0.28 %, 0.54 %,
1.04 %. S0 stratum: dev0448 20 accepted (V 10, W 5 all one text, N 5); dev1246 12 (V 7, D 2, W 1, N 2); Dec-4 merged
11 (V 4, D 3, W 2, N 2). The Dec-4 NF is counter 44406886 (section 9, Q5). The three Uc groups are neighbours of
the two S0 W groups (44406372, 44407020), adjacent in the same failing record.

Other Dec-4 per-recording runs (low coverage 0.31 to 0.73; they overlap each other, do not sum) are in the evidence
file.

### 7.2 CRC detection power

A single-column error (16 error bits) or a two-column error (32 bits) in `ks[12..15]` in a worst-case six-block L = 92
record: the CRC syndrome map has rank 16 for six block patterns and 15 for two (`a1 {0,1}`, `a2 {4,5}`), so the
aliasing probability is 2^-16 or 2^-15 per record per wrong group. The audit measures a decision already made; it is
not a key search and has one CRC trial per record (answering the CRC-16 many-trials concern).

### 7.3 Planted-error control

60 planted per set, seed 20261205, spacing > 4 counters, S5 groups. dev1246: 57 flagged, 3 blind (became N), 0 left
V or D. dev0448: 58 flagged, 2 blind, 0 left V or D. Total 115 of 120 flagged, d_lo = 0.9144. By kind (flagged of
planted): one_byte 31 of 32, one_column 42 of 45, both_columns 42 of 43. 0 planted groups ended Uc. Collateral
(unplanted V/D that turned failing): 44 on dev1246 and 56 on dev0448 under the conservative count, all neighbours
in failing records (this is why Uc and the adjudicated count exist).

### 7.4 Other checks

* M8 selectivity. Audited groups with M8 < 5: 8 wrong of 34 (dev0448 5 of 15, one text; dev1246 1 of 10; Dec-4
  merged 2 of 9); the wrong ones had M8 0.23 to 1.35; right keys sit at every value from 0.16 to 4.95 (10 right below
  2.5, 16 right in 2.5-5). In S5, 0 adjudicated failures in 1016 and 577 audited dev groups.
* Cluster saturation: dev0448 cumulative clusters 54, 108, 206, 206, 209 at 12.5, 25, 50, 75, 100 percent of audited
  groups (27.4 minutes); dev1246 36, 68, 126, 173, 173 (13.6 minutes). Mean 4.86 and 3.34 groups per cluster. Every
  cipher-tail instance is distinct (no exact ciphertext repeat) but clusters have more than one key; the same text
  with different keys gives the same solver outcome (same M8, same repair), so clusters, not groups, are the
  independent units.
* Dictionary false-confirm (A2): top-10 LM runner-up single-column wrong keys in columns 6 and 7 for verified S5
  groups: 24 of 19,560 matched a seed at another stream index on dev0448 (24 of 1956 group-column pairs, 1.2 %),
  7 of 11,060 on dev1246 (0.63 %).
* Codec gate (4.3): ACELP, 794 verified groups with >= 3 ACELP role-1 words, three random wrong values per group.
  Right key: 3 of 794 groups with >= 2 flags (0.4 %). Wrong `ks[13]`: 784 of 2382 (32.9 %); wrong column 6: 779 (32.7 %);
  wrong `ks[11]` 0.9 %, `ks[12]` 0.8 %, column 7 1.2 % (not distinguishable from right). TCX20 (dev0448, 978 verified groups):
  right 0 groups with >= 1 flag; wrong `ks[14]` 59.9 %, `ks[11]` 46.3 %, `ks[13]` 42.7 %, `ks[12]` 21.1 %, `ks[15]` 4.3 %. HQ: right
  0.9 %; wrong `ks[14]` 1.0 %, `ks[15]` 0.9 % (blind), `ks[11]` 44.5 %, `ks[12]` 13.7 %. TCX/HQ power measured on dev0448 only.
* Role-1 ACELP exposure (role-1 words with mode byte 0x50-0x9f in S5 accepted groups, by status): dev0448 2989 words,
  80.7 % in V, 87.7 % in V or D; dev1246 4320 words, 88.6 % and 93.8 %; Dec-4 merged 7263 words, 58.4 % and 80.3 %.
  A live CRC gate on role-1 fill would have dropped 11, 6 and 20 percent of the words (V and D kept) or 19, 11 and 42
  percent (V only), and removed 0 observed adjudicated S5 failures (not recommended, Q6).

## 8. Fixed parameters

| Name | Value |
|---|---|
| M8_MIN (S5 / S0 split) | 5.0 (the existing `ACCEPT_MARGIN`) |
| Fill block | 16 x 0xBB |
| Header rule | b0 & 0x58 == 0; L = ((b0 & 7) << 4) \| (b1 & 0x0F); L even in 2..92 |
| Record | nb = ceil((L + 4) / 16) blocks; CRC = crc_hqx(R[:L+2], 0xFFFF) XOR 0xFFFF, big-endian |
| Fully inside | 16 (k + 1) <= L + 4 |
| Cluster id | SHA-256 of the first 12 record bytes |
| Seed block | fully inside a crc_ok record, >= 8 distinct byte values, not fill; tie: lowest stream index |
| Near-fill | 12 <= number of 0xBB bytes in a 16-byte block <= 15 |
| Repair search | single column, 8 columns x 65535 values; PLAUS = -10.0 nats; W iff exactly one plausible CRC-valid repair |
| Model | `models/kcbs-text-keys-v1.npz`, sha256 a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321 |
| Bound | exact one-sided 95 %, `scipy.stats.beta.ppf(0.95, x+1, n-x)`; rounded up to 0.01 percentage points |
| Tier thresholds | N_c 299 and 59; coverage 0.80 |
| Planted control | seed 20261205; 60 planted; spacing > 4; minimum 30 |
| Codec gate | ACELP >= 2 flags, TCX20 >= 1 flag, >= 3 words, HQ unused; spacer 4 erased slots |
| Shuffled-key test seed | 20261205 |

## 9. Open questions (owner, and Mythos where marked)

* Q1 Headline unit. Cluster level (recommended) or group level. Cost of cluster: the bound is looser (dev 1.4 to
  1.7 % versus 0.3 to 0.5 %) and N_c >= 299 is probably unreachable on a fixed carousel of about 200 texts
  (saturation, section 7.4), so the bounded tier may never be reached and the best honest wording is "partial".
  Cost of group level: it counts about 3 to 5 groups of one text as independent and overstates the evidence by
  that factor. Recommendation: keep cluster level and do not lower the tier thresholds; ask whether a longer
  capture brings new texts (unmeasured).
* Q2 Ceiling for default-on role-1 fill. Recommendation: none in M1 (report only, rule W8). A ceiling would be a
  numbered protocol amendment; at zero failures 2 % needs 149 clusters, 1 % needs 299. Cost of adding one: it
  may be unattainable on the carousel and would turn an honest "partial" into a failed gate.
* Q3 M8 >= 5.0 versus lower. Keep 5.0. Cost: 1.7 % (dev0448), 1.9 % (dev1246), 2.2 % (Dec-4 merged) of accepted groups
  lose role-1 use. At M8 < 5 the dev audit finds 8 wrong of 34 audited and right keys exist at 2.5-5 (16 right,
  0 wrong, too few to bound). Lowering to 2.5 would need 299 clusters in that band to bound.
* Q4 (Mythos) Is a single CRC-16 trial per record acceptable given the earlier caution about CRC-16 confirming keys
  under many trials? The audit measures one decision, no search; worst case 2^-15 per record per wrong group,
  planted control 0 of 120 passes, dictionary mechanism 0.6 to 1.2 % conditional on a wrong key. Cost of refusing:
  none for role-1 use (nothing else gives a bound); the report would be descriptive only.
* Q5 (owner and Mythos) Role-0 escape. Group 44406886 (Dec-4 edo 220757 and the merged pair) has M05 39.4, M8 20.08,
  a clean role-0 EVS audit and a block of 14 fill bytes with bytes 0-1 different: almost surely wrong `ks[0..1]`.
  It would also explain the reflabel misfit seen on that recording (probable, not CRC-proven). Protocol section 7 quotes 0 errors
  in 1,782 labelled (sealed TEST); this is one out-of-sample data point against it. Recommendation: report such
  cases (R2) with no change of claim; extend the same audit to the role-0 key as a free by-product. Cost: none
  beyond reading the list.
* Q6 Live CRC gating of role-1 fill inside the replay. Not recommended: it would drop 6 to 20 percent of the S5
  ACELP role-1 words if V and D groups are kept, 11 to 42 percent if only V groups are kept (section 7.4), it needs
  later data units that the causal path does not have, and it would have removed 0 observed adjudicated S5
  failures. Cost of declining: none.
* Q7 Optional reflabel run (Tier D) if streams are up. Recommendation: no new work; weakest source and covers
  `ks[11], ks[12]` only.
* Q8 Grammar drift on a new capture. A changed record grammar only lowers coverage (records not parsed), never
  creates a false V; stage 2 prints the record-state counts so a collapse is visible (FB2).

## 10. Hygiene and non-claims

* Unverified: the header grammar (inferred from data, consistent with the solver's header prior) on the
  registered capture; independence of clusters and the function-of-text assumption; the registered capture's
  coverage and number of distinct texts; counter 44406886 is probable, not CRC-proven; DEV is in-sample for the
  v1 model; TCX and HQ gate power is from dev0448 only; per-byte codec harm is taken from the A1 document; the
  Dec-4 per-recording numbers overlap.
* The audit certifies the 16-byte key of audited groups. It says nothing about `ks[16..42]`, the copied
  j5..j10, the audio, or the unaudited N groups, which are exactly the groups a wrong key can hide in (a wrong key
  in a fill or header block can stop a record from parsing); coverage and the S-bound are printed for that reason.
* No raw audio, no change to listener v3, `scripts/group_text_keys.py` or `models/`; stage 2 adds files under
  `examples/dec05/m1-capture/` only.
