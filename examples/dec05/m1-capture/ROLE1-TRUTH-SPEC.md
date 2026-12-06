# ROLE1-TRUTH-SPEC: truth for role-1 key bytes 12-15

Status: SPEC, stage 1c, revision 2 after the independent stage-1 review of 2026-12-05
(`examples/dec05/m1-capture/spec-reviews/role1-review-stage1.txt`), the stage-1b re-review (`role1-rereview-stage1b.json`),
the cross-spec consistency report (`consistency-stage1b.json`), the Mythos reply of 2026-12-05
(`docs/consult/mythos-specs-reply-2026-12-05.md`, advice, decides nothing) and the interface contract v2 (items C-1 to
C-13) fixed by the orchestrator; written before any registered capture data exists.
For freezing by a commit that precedes the first registered block being analysed. Stage 2 implements it as
`examples/dec05/m1-capture/role1_audit.py` plus tests (3.13, 6.10); this document is the contract and the implementation
may not choose anything this document fixes. Choices that belong to the owner or to Mythos are applied here with the
recommended option, marked inline as [PENDING DECISION <id>: owner|Mythos|both] at the first point of use, and listed with
question, recommendation, cost of each option and dependencies in the table "Pending decisions" in section 11; a frozen
spec has that table empty.

Names fixed by the orchestrator. "Accepted" means live-accepted (1.2: the top key only, rule LA). The margin strata are M8HI
(accepted, non-idle, margin8 >= ACCEPT_MARGIN = 5.0) and M8LO (accepted, non-idle, margin8 < 5.0); stage 1 called them S5
and S0, and ANALYSIS-SPEC.md cites them as ROLE1:M8HI and ROLE1:M8LO. M8HI stays non-idle. The role-1 use set is M8-usable =
M8HI plus the groups of idle provenance (status I): ANALYSIS-SPEC S1_m8 = M8HI plus the idle S1 groups, and the
LISTEN-SESSION-SPEC post-filter set is M8-usable (contract C-4). Groups of idle provenance (accepted without a margin) form
their own row, I, everywhere a stratum table is printed. The statuses S1..S7 belong to ANALYSIS-SPEC section 4.2 and are
not used here. The group statuses of this spec are I, V, W, Uc, U, NF, D, N (section 3.4); report items are T1..T11
(section 6); tests are TS1..TS24 (6.10); pending decisions are R1 to R11 (R4 of revision 1 is merged into A5) and the cross-spec
ids A2, A4, A5, A14, X1, X3 and X4 (section 11); an id written A2 or A5 inside the marker [PENDING DECISION ...] is a pending
decision, while the source labels A1, A2 (dictionary), B, C, C2 and D of section 2 are evidence sources and are never written in a
marker.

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
| D5 | What is audited, and what the receiver does | Live-accepted non-idle groups with M8 >= 5.0 (M8HI), per capture and frequency, keys exactly as the replay used them; accepted means the TOP candidate passed the isolated per-candidate role-0 audit (rule LA, 1.2; alternative-candidate rescues are a separate reported line, never accepted, never audited) [PENDING DECISION A14: owner]. M8LO is reported (counts and role-1 exposure) and never carries a claim; idle groups are their own row. Role-1 fill and role-2 and role-3 solved slots must be gated by M8 >= 5.0 or idle provenance (rule RF, 1.5; the role-1 use set M8-usable) [PENDING DECISION X3: both]; the shipped receiver as built does not do that; the conformance is the wrapper module receiver_m8.py (contract C-3, no pinned file edited) and the headline sentence says which receiver the report describes [PENDING DECISION R5: owner]. |
| D6 | Headline | The CRC-only count: V groups plus failing groups (n_crc = V + F_cons); the dictionary count D stays out of the headline [PENDING DECISION R2: Mythos]. One-sided exact Clopper-Pearson 95 % upper bound on the failing fraction of audited groups at GROUP level, H_g = u(F_cons, n_crc), on the conservative failure count F_cons, with the adjudicated bound A_g beside it [PENDING DECISION R1: owner]. Printed beside every bound: the audit coverage, the correlation caveat (the same text occurs under several group alignments), the cluster-level sensitivity line H_c over N_c texts, the D and Uc counts and shares of audited groups, and the supplementary bound that includes D. Unit: per capture and frequency, all blocks of the session manifest in one call. |
| D7 | Wording tiers | By group count n_crc and audit coverage (n_crc / accepted M8HI), tested on unrounded values: bounded (n_crc >= 299 and coverage >= 0.80), partial (59 <= n_crc <= 298, or n_crc >= 299 with coverage < 0.80), not measured (n_crc < 59, zero accepted groups, or a gate, control or input failure) [PENDING DECISION R1: owner]. These replace the cluster-level tiers of revision 1 (change log below). |
| D8 | Controls and gates | Planted-error control (seed 20261205, 60 planted per frequency); grammar-validity gate (3.10); cluster-invariance gate (3.11), which withdraws only the cluster-level sensitivity line. Any planted group left V or D invalidates the audit. |
| D9 | Read-out | The report states no pass of its own. The pre-committed read-out rule RR (6.9) turns the report into one fixed sentence per frequency [PENDING DECISION R3: owner]. RR is a report sentence only: it does not change the policy table of protocol section 1 until the owner amends the protocol, and LISTEN arm S plays role-1 fill in M8-usable groups whatever the RR result (contract C-8) [PENDING DECISION X4: owner]. |
| D10 | Honest fallback | Section 6.6, four fixed statements (FB1 to FB4). |
| D11 | Rounding | One rule everywhere: a printed percentage is 100 x value rounded UP to two decimals, ceil(v x 10000 - 1e-9) / 100. Every test (tiers, gates, withdrawal, RR) uses the unrounded value. |
| D12 | Role-0 transform codec gate | Section 4.5: the protocol section 7 "codec-gate audit" of role-0 frames, owned by this spec (ANALYSIS-SPEC 3.6 points here), per frequency, report only, no bound [PENDING DECISION X1: owner]. |

Finding that shaped D6 and D7. The distinct carousel texts saturate, and the stage-1 cluster id counted every text
twice: header byte 0 bit 7 toggles on every carousel repeat (0x05 and 0x85). With the corrected id (3.3) the CRC
population holds 105 clusters on dev0448, 92 on dev1246 and 78 on the merged Dec-4 pair (FEASIBILITY, 7.1). On dev0448
the cumulative cluster count is 105 of 105 at 50 percent of the groups and on dev1246 89 of 92 (7.4). So on a fixed
carousel of 80 to 105 texts N_c stops growing with airtime, a zero-failure cluster bound cannot go below about 2.82
percent (105 texts) however long the capture runs, and a cluster-level bounded tier (N_c >= 299) is unreachable unless the
registered capture carries about 300 distinct texts. Stage 1 quoted a floor of 1.4 percent; that was the double count.
Whether another night carries different texts is unmeasured; T10 measures it on the registered capture.

Change log, revision 2 (headline unit and tiers). Revision 1 drafted tiers on carousel-text clusters (bounded at N_c >= 299
and CRC coverage >= 0.80, partial at 59 <= N_c <= 298) with a cluster-level headline. Review found them unreachable: the
carousel holds about 80 to 105 distinct texts (78 to 105 on the development rows), so the zero-failure cluster bound cannot
go below about 2.8 to 3.8 percent (2.82 at 105 texts, 3.21 at 92, 3.77 at 78) however long the capture runs, and the bounded
cluster tier could never be reached. The draft was replaced before any registered block was opened. The reason for the group
level is the Mythos reply (Q2): a key error is a per-group event, so the group is the unit of the claim; the cluster-level
figure is kept as a sensitivity line that guards against a systematic grammar or reassembly fault repeating across groups
of one text. The numbers 299 and 59 are unchanged and are now group counts: they are the smallest counts whose zero-failure
one-sided 95 % bounds are 1.00 and 4.96 percent (5.1), with audit coverage >= 0.80 as before; no number of the draft was
lowered after data were seen, the counted unit changed. The correlation caveat (5.1) is printed beside every group-level
bound. The replacement is written into this spec before the freeze (the frozen protocol and plan fix no tier) and is
recorded as pending decision R1 (owner).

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
* Live acceptance, rule LA (contract C-3) [PENDING DECISION A14: owner]: a group is accepted only if the TOP candidate
  (choice 0) passes the isolated per-candidate role-0 audit and margin5 >= ACCEPT_MARGIN (or idle provenance); there is no
  alternative-candidate fallback and no neighbour pass. The audit population is therefore accepted AND choice == 0 (a keys
  file may carry accepted = true for a later candidate only if the replay still ran the fallback; such rows are ignored
  here). A group where only an alternative candidate (choice 1 to 5) would pass is a rescue: choice > 0 with margin5 >=
  ACCEPT_MARGIN, whatever the accepted flag says. Rescues are counted per frequency and listed by counter (T2, key
  `rescue`); they are never accepted, never used by the receiver, never audited and in no stratum. FEASIBILITY (Dec-4
  merged, fixtures `inputs_dec4merged.csv` and `interface_dryrun.json`): 0 accepted groups have choice > 0 and 0 rescues
  (the one group with choice 3, counter 44407245, has margin5 0.044); the dev0448 and dev1246 keys files carry no choice
  field, so their rows are read as choice 0.
* Completeness (contract C-5): the min_phases = 3 test is applied to the merged, mixed-receiver admitted set of
  ANALYSIS-SPEC 3.3: a group is complete only if all three phases (12 data units) are held, each unit possibly from a
  different receiver; the solver and this audit see the merged bytes and no receiver identity. T9 prints per frequency how
  many complete groups are mixed-receiver, read from the optional column `mixed_rx` of `groups_<kHz>.csv` (1 iff the
  earliest admitted copies of the three phases do not all come from one receiver); if the column is absent the line reads
  "mixed_rx column absent".
* Bytes 12-15 are covered by neither M05 nor the role-0 EVS audit (which unmasks `ks[0..10]` only). Protocol
  section 7 therefore requires M8 >= 5.0 wherever role-1 bytes are used: role-1 fill, the optional TCX20
  committer, role-1 pseudo-hidden truth. This spec defines M8HI = accepted, non-idle, margin8 >= 5.0 and M8LO =
  accepted, non-idle, margin8 < 5.0. A group is idle iff margin8 == +inf (idle-provenance groups carry an exact key
  from the fixed idle message); it is status I (3.9), belongs to neither stratum, forms its own row wherever a
  stratum table is printed, and together with M8HI makes the role-1 use set M8-usable (rule RF, 1.5; contract C-4).
* margin8 is the eight-column margin of the best (top) candidate (ANALYSIS-SPEC 3.4, margin_all8; the solver's `margin`
  field, not a recomputation). The stratum test uses margin8 as saved, on its float32 value. Rows with choice > 0 are
  rescues (above) and never reach a stratum. FEASIBILITY: no accepted group has choice > 0 on the Dec-4 row; the dev rows
  have no choice field.
* The solver's score never evaluates the record CRC: the CRC columns are scored with a flat 1/65536 mixture term and
  `crc16` is called only by the idle-message check (by grep of the file). That is why a CRC audit of its output is
  not circular.

### 1.3 Where role-1 bytes 12-15 are used in M1

* `scripts/keyed_listen.py`, role-1 ACELP fill (mode byte 0x50-0x9f): j0..j4 exact from `ks[11..15]`, j5..j10
  copied from the preceding role-0 word. This is the default use.
* Optional TCX20 role-1 `j5..j8` committer: off by default (protocol section 5).
* Role-1 pseudo-hidden truth (protocol section 7).
* Role-2 and role-3 ACELP words solved by the hidden-role LSF solver (protocol section 1, v3): the solver finds their
  keys using the role-1 fill word, so they depend on `ks[11..15]` indirectly (1.5).
* Each use requires M8 >= 5.0 or idle provenance (M8-usable) by protocol section 7 (rule RF, 1.5).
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

Wording of the audit claim (contract C-10; used verbatim here and in ANALYSIS-SPEC 3.6) [PENDING DECISION A5: both].
Outputs say isolated per-candidate role-0 audit. The 0.17 percent bound of protocol 7 (0 errors in 1,782 labelled
sealed-TEST groups) was measured with the batch harness (shared decoder state, alternative-candidate fallback, neighbour
pass); the live gate is a different decision function; on 757 development groups it differs on 1; no bound is claimed for
the live gate until a registered capture measures its own error rate. The same sentence is the field
`role0_audit_wording` of `role1_truth_<kHz>.json` (3.8) and is printed in T9.

Context of the replay keys. The replay keys use prev_unit (the last plaintext text unit of the previous group, rule
R_complete of ANALYSIS-SPEC 3.5) only when the previous group is complete and ready in time, so the context is causal; a
live receiver has prev_unit only if it runs pass 1 on the previous group, which is a receiver design choice and not part of
the measured gate (the field `prev_used` records it per group). next_unit is never used: the neighbour pass of the batch
harness conditions on later groups, is not causal and is NOT part of the live rule (top key only, isolated audit, no
fallback; rule LA, 1.2). Training contamination: the character model v1 was trained on DEV text (7.0) and, as the Mythos
reply says (advice, not verified here), on general Korean text; whether the 1,782 labelled sealed-TEST groups overlap the
text the model was trained or fitted on is not stated in the protocol and is unknown to this spec; nothing here claims they
are disjoint.

### 1.5 Role-1 fill rule RF and the receiver as built

Rule RF (protocol section 7, instantiated; contract C-3) [PENDING DECISION X3: both]: the role-1 fill, the committer and
role-1 pseudo-hidden truth use `ks[11..15]` of a group only if the group is accepted AND margin8 >= ACCEPT_MARGIN (5.0), or
has idle provenance (margin8 = +inf): the group is M8-usable (1.2). In every other accepted group (M8LO) every role-1 fill
slot AND every role-2 and role-3 SOLVED slot of the group is concealed, because the hidden-role LSF solver finds the role-2
and role-3 keys using the role-1 bytes (the LISTEN-SESSION-SPEC re-reviewer perturbed the role-1 key bytes in the pinned
LSF stage: the role-3 key changed in 16 of 27 records and the role-2 key in 9 of 28; LISTEN-SESSION-SPEC section 4.2 gates
the same set). A group that is not accepted has no keyed slots (protocol section 1: conceal, or PLC when missing).

The shipped receiver as built does not implement RF. `scripts/keyed_listen.py` (`keyed_timeline`) uses `ks[11..15]`
for role-1 ACELP words in every accepted group, `examples/dec04/scheduler/scheduler.py` calls
`keyed_timeline(..., accepted, 'fill')`, and ANALYSIS-SPEC section 4.2 keeps S1 for all accepted groups and carries
the M8 test only as the sub-count S1_m8; neither receiver file reads margin8 (stage-1 review, grep over scripts,
examples/dec04 and examples/dec05/m1-capture; the two receiver files were checked again in this revision). So the receiver as
built applies role-1 fill in M8LO groups, the stratum where the audit finds wrong keys (FEASIBILITY 7.4: 8 wrong of 34
audited M8LO groups, against 0 adjudicated failures in M8HI). The M8 gate is
implemented in a NEW module `examples/dec05/m1-capture/receiver_m8.py` that wraps the pinned scheduler output (RF above
and the top-key-only acceptance LA of 1.2); no pinned file (`keyed_listen.py`, `scheduler.py`, `group_text_keys.py`,
`mode_mix.py` after the comment-only edit already pinned) is edited (contract C-3). If a pinned file must change, the change
is committed before the freeze commit and one script regenerates the pin tables of ANALYSIS-SPEC 6.5, LISTEN-SESSION-SPEC
3.1 and 3.12 of this spec, and `pins.json`, in that commit. This is a dated receiver change (2026-12-05, stage 1c) that
makes the receiver conform to protocol section 7; it is conformance, not a policy change [PENDING DECISION R5: owner].
Gating the inputs in the wrapper is not a change to listener v3 (the frozen v3 and `models/` are untouched). Whether v3
reads `ks[11..15]` by another path: yes, the hidden-role LSF solver does (answered by the LISTEN-SESSION-SPEC re-review),
which is why the role-2 and role-3 solved slots are gated too. Development figures made with the loose fill (the Dec-4
renders and the 0.699 / 0.750 listening figures) predate this change; LISTEN-SESSION-SPEC carries the provenance note. The
conformance test of receiver_m8.py (no change on groups without M8LO; M8LO role-1 fill and role-2 and role-3 solved slots
concealed; pins unchanged) is a stage-2 orchestrator step; its id and sha256 are printed when `--rf-gate gated` is chosen.
Until the wrapper is in use: (a) T3 prints the role-1 fill words that M8LO groups contribute and the M8LO status counts next to the
M8HI headline; (b) the headline sentence states what the receiver as built does (6.5, field rf_gate); (c) the report
makes no claim about words taken from M8LO groups.

### 1.6 Receiver-independent reading of the bound

The bound is a bound on the key of groups that the replay accepted at M8 >= 5.0. It speaks about role-1 words only
under RF and P1. With the receiver as built, role-1 words from M8LO groups, and the role-2 and role-3 solved words of
M8LO groups (which rest on the role-1 bytes), are outside every bound in this spec.

## 2. Source inventory

"Needs" is the number of CRC-population groups (n_crc, group level; the same number of distinct texts at cluster level) for
a zero-failure one-sided 95 % bound (rounded UP, D11): 59 -> 4.96 %, 99 -> 2.99 %, 149 -> 2.00 %, 299 -> 1.00 %, 598 -> 0.50 %.

| Src | Measurement | Can prove | Cannot prove | Needs | False-pass risk | Role |
|---|---|---|---|---|---|---|
| A1 record CRC | Re-assemble fill-delimited records from keyed tails; CRC-16 of header+text equals the CRC field | The full 16-byte key of every group with a block fully inside a CRC-valid record (any one block pins all 16 bytes, so bytes 12-15) | Groups in no complete record (N). Anything about `ks[16..42]`, role-1 payload bytes j5..j10, audio | n_crc >= 299 for 1 % (group level) | A wrong key passes only if the CRC aliases. Rank analysis: <= 2^-15 per record per wrong group (rank 15 for two block patterns, 16 otherwise; 7.2). Planted control: 0 of 180 planted groups stayed V or D (three development sets, 7.3) | Primary (V); headline |
| A2 dictionary | One of the group's three plain blocks equals (16 bytes) a seed block taken from a CRC-valid record elsewhere (>= 8 distinct byte values, not fill) | The key of that group, weakly | A block whose true text differs from the seed (digits mutate) | as A1 | A wrong key passes only if the solver's LM-plausible wrong text equals a known seed block. FEASIBILITY: 0.18 to 1.23 percent of (group, column) pairs for top-10 LM runner-up wrong keys (7.4). Disclosed mechanism, not zero | Supplementary (D); not in the headline |
| B near-fill | A block with 12-15 of its 16 bytes equal to 0xBB | Refutes: a fill block never carries 12-15 fill bytes with the rest wrong | Cannot confirm anything. Exact fill (16 of 16) is common and weak, not used | n/a | Natural false alarm none seen on dev (zero in V groups) | Failure (NF); in the headline; takes precedence over D |
| C codec gate | Traced EVS decoder on role-1 words unmasked with `ks[11..15]`, flags bfi or BER_detect | Refutes some errors: ACELP `ks[13]` (29 % of groups at >= 2 flags), TCX20 `ks[14]` strongly and `ks[11..13]` partly | Nothing sees ACELP `ks[11]`, `ks[12]`, `ks[14]`, `ks[15]`; TCX20 `ks[15]` barely; HQ sees none of `ks[14]`, `ks[15]` | n/a (refute only) | n/a (never confirms) | Diagnostic only (4.3); its V-group false-alarm rate tests premise P1 |
| C2 role-0 codec gate (4.5) | Traced EVS decoder on the role-0 words of accepted groups that hold at least one TCX20 or HQ role-0 word, unmasked with `ks[0..10]`, flags bfi or BER_detect, one decoder call per group | Reproduces the acceptance audit on the keys as used: a flagged frame in an accepted group means the stored key and the decoder disagree | Nothing about `ks[11..15]`; accepted groups passed this check by construction (expected 0 flags) | n/a | n/a | Report only (4.5): the protocol section 7 codec-gate audit |
| D reference labels | `examples/dec05/reflabel` labels where an aligned reference stream exists | Agreement of `ks[11], ks[12]` only | `ks[13..15]`. Has its own failure rate (2.6 % on Dec-4 labels) | many | high | Optional diagnostic, never in a bound |
| M8 margin | Solver internal score gap | Nothing (it is the decision under test) | Everything | n/a | n/a | The gate, defines M8HI |
| rejected | Two-receiver agreement | nothing: both receivers hold identical data units (merge dropped 0 conflicting units on Dec-4) | | | | not evidence |
| rejected | Key-schedule structure, consecutive-group continuity, UTF-16 validity, near-match | none holds a sound refutation or confirmation: near-match of 12 of 16 equal bytes between non-identical blocks is common because bulletin digits mutate | | | | not used |

Reference-free test with real power: yes, A1 (with A2 and B as supplements). It is specified in full in
section 3. The codec gate has partial refutation power only and is never a truth source.

## 3. The audit (normative)

### 3.1 Inputs

Per frequency, one call over the whole session at that frequency. The blocks are EXACTLY the blocks of the session manifest
`examples/dec05/m1-capture/results/session/session-manifest.json` = {version: 1, spec_sha256, blocks: [{block_id,
manifest_sha256, report_sha256}]}, sorted by (UTC date of B0, B0) and committed before aggregate_blocks, this audit and the
LISTEN generator run (contract C-2; ANALYSIS-SPEC 4.9) [PENDING DECISION A2: owner]. Every committed block manifest enters
the audit and no block can be left out after its numbers are seen; every cross-block output states which blocks entered.
The audit refuses (reason `block_not_in_manifest`) a block directory or a frequency that is not in the session manifest, and
refuses (reason `manifest_mismatch`) a block whose committed block manifest
`examples/dec05/m1-capture/blocks/<block_id>/manifest.json` does not hash to manifest_sha256 or differs from the copy in the
block's `block.json`, whose `report.json` does not hash to report_sha256, or whose spec sha256 differs from the session
manifest. The replay output tree of a block is read from `OUTROOT/<block_id>/` (3.13).

Per-block validity (contract C-1). The `report.json` of a block is {spec_sha256, constants: {T_REF_MS: 1795934381232, C_REF:
44000000, W_MS: 300000, D_MS: 4000, LAMBDA_MS: 0, ACCEPT_MARGIN: 5.0}, pins, canary, frequencies: {<kHz>: {valid: bool,
reasons: [str], partial: bool, stage: str, outputs: {file: sha256}, checks: {}, totals: {}}}}. The audit reads the constants
from report.json, asserts them equal to the values above and equal across blocks, and asserts ACCEPT_MARGIN equal to the
value imported from `scripts/group_text_keys.py` and to 5.0 (reason `constants_mismatch`). If the report of ANY block of the
session has valid = false (reason `valid_false`) or partial = true (reason `partial`, the 3 h stop of ANALYSIS-SPEC 6.4) at
this frequency, the WHOLE frequency is refused: nothing is dropped, nothing is re-run on the remaining blocks, the output
lists every block of the session with its valid, partial and reasons for that frequency, and FB2 applies (the frequency is
reported as not measured, never silently dropped) [PENDING DECISION A2: owner]. A block whose report has no entry for the
frequency is listed as absent and is not a refusal; a frequency absent from every block has no output.

Reads, per block, from its tree (ANALYSIS-SPEC 6.2, dtypes exactly as written there):

* `keys_<kHz>.npz`: `counters` (N,) uint32 ascending; `ks` (N,16) uint8; `accepted` (N,) bool, as the replay applied it (in-time
  keys only); `margin5` and `margin8` (N,) float32 (+inf marks idle provenance); `choice` (N,) int16 (0..5, -1);
  `t_complete_ns` (N,) int64; `prev_used` (N,) bool; rows only for complete_in groups. The audit casts on load: counters
  to int64, margins to float64 (an exact widening of the float32 value), and tests margin >= 5.0 on the float32 value, as
  ANALYSIS-SPEC 5.1 does.
* `units_<kHz>.npz`: `counters` (M,) int64; `phases` (M,) uint8 in 0..2; `du` (M,716) uint8, the merged data unit exactly as
  the replay passed it to the solver; `held` (M,) bool; `in_time` (M,) bool. The audit uses the rows with held and in_time
  true. It never re-merges or re-orders units and never applies a first-copy rule (conflicting units were already dropped by
  the replay, ANALYSIS-SPEC 3.3).
* `units_<kHz>.json` (the sidecar): frequency_khz, cutoff {base: t_ref, D_MS: 4000, LAMBDA_MS: 0}, npz_sha256, the cell
  stems with their input hashes, the manifest commit and the spec sha256 (contract C-1). The audit checks frequency_khz, D_MS
  = 4000 and LAMBDA_MS = 0, and that the sha256 of `units_<kHz>.npz` equals npz_sha256 and the hash that report.json lists
  under outputs for that file; the same outputs check is made for `keys_<kHz>.npz`.
* Padding rule: per block the audit works over the union of the counters of both files; a counter with a units row and no
  keys row gets accepted = false and ks = 0 and has no entry in the block table. An accepted group must have its three
  phases in the units file; if one is missing the frequency is refused (FB2, reason units_incomplete) and the counters are
  listed.
* `groups_<kHz>.csv` (columns window_ms, edge, prov, and the optional mixed_rx) for the T8 music windows, the T9 prov versus
  margin8 consistency check (a disagreement is listed in T9, no effect on statuses) and the mixed-receiver count (1.2);
  `labels_<kHz>.json` (its `programmes` rows and window labels) for T8.
* The frozen `models/kcbs-text-keys-v1.npz` (sha256 `a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321`),
  used only by the localisation 3.7. If `margin8` is not in the keys file the audit does not run and the report says "audit
  not available" (FB2, reason margin8_missing).

Pooling across blocks. The block table (3.2), the records (3.3), the statuses and the localisation are computed per block
(no record spans blocks, as no programme does, ANALYSIS-SPEC 4.9). Counters must be unique and ascending across the blocks
of the frequency in session order (reason `counter_overlap`). The seed blocks of status D (3.4), the cluster ids, N_c and
every count are pooled over the blocks in session order, so a cluster seen in two blocks is one cluster. T10 shows the
composition per block and per night. Group time: T(c) = T_REF_MS + (c - C_REF) x 1200 ms (ANALYSIS-SPEC 1.4, constants
from report.json) is the time of counter c in T4, T8 and T10; t_complete_ns (receiver clock, about T(c) + 3.7 s) is never
used for binning. Block ends (contract C-12): the recorder of a block stops about 10 s before B1 (ANALYSIS-SPEC GUARD = 10 s), so
the last one or two groups of a block can be incomplete; they are absent from the keys file or not accepted and the audit treats
them like any other unaccepted group, a record cut by the block end is `incomplete`, and the last 30-minute bin of T4 and T10 of
a block can be short. Pins, interpreter and entry point: 3.12 and 3.13.

### 3.2 Block table

For every live-accepted group c (any stratum, idle included) and phase p: `blk[3c+p] = bytes(du_c_p[698:714] XOR ks[c])`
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
  proxy on every capture. Failures repeat with the text on the development data: the five dev0448 failing records at
  323-group spacing are one text (one cluster id, with b0 alternating 0x85 and 0x05). The solver outcome is not exactly a
  function of the text: the margin is a gap between candidate keys whose plaintexts are the cipher XOR the candidates, so it
  also depends on the key (FEASIBILITY, 7.4: the same text at the same offset in its record has an M8 spread above 1e-3 in
  34 of 134 such families on dev0448 and in 2 of 11 on Dec-4 merged); the function-of-text assumption is listed in
  section 10.

A block is "fully inside" a record iff 16 (k + 1) <= L + 4 for its index k in the record (so every byte of it is
header, text or CRC and is covered by the CRC).

### 3.4 Statuses (one per accepted group; precedence top to bottom, first match wins)

1. I: idle (margin8 == +inf). Evaluated first: an idle group is never V, never a suspect, never planted and is
   excluded from every bound; it has its own counts-only row (3.9).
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

Audited = V + W + Uc + U + NF + D (status I excluded): the groups for which the audit reached a verdict. What audited
requires for key bytes 12-15, fixed in advance (Mythos reply Q2): the CRC verdict of a group speaks about the tail bytes
under key bytes 12-15 only if the record CRC span includes them, i.e. some block of the group is fully inside a parsed
record (3.3: 16 (k + 1) <= L + 4; bytes 12-15 are the last four bytes of a block). That holds for every V group by
definition. A failing group (W, Uc, U) that owns only the partial last block of every failing record containing it, so
that no block of the group lies fully inside a record, is refuted in the covered columns only: it stays in the failure
count (it enters x and n_crc, which can only raise the bound), and it is counted as F_nospan and listed (T2). NF groups
are refuted by the fill grammar and D groups are confirmed by the dictionary equality of a whole block; neither is a
CRC-span verdict, which is why D stays out of the headline. In the report "checked groups" means the n_crc population (V and
failing groups, 3.6) and "audited" means the larger set of this section that includes D. FEASIBILITY: moving NF before D
changes no status on any of the three development sets (regression.json, summary_masked_dfirst versus summary_new); F_nospan is
0 and no V group lacks a fully inside block on the three development rows (column span12_15 of the status fixtures).

### 3.5 Suspects

For each `crc_fail` record, every accepted non-idle non-V group owning a block of the record (fully inside or the
partial last block) is a suspect of that record. D and NF groups are suspects (they are not exempt).

### 3.6 Counts

Per stratum (M8HI, M8LO) and per frequency, over the pooled blocks (3.1); the idle row I carries counts only:

* accepted = non-idle live-accepted groups of the stratum. Audited = V + W + Uc + U + NF + D (3.4).
* Failures, adjudicated: F = W + U + NF. Failures, conservative: F_cons = W + U + Uc + NF. F_lo = F_cons of M8LO (the
  field of the as_built sentence, 6.5). F_nospan = W, Uc and U groups with no block fully inside a record (3.4).
* CRC population: n_crc = V + F_cons; n_crc_adj = V + F.
* Cluster counts (the sensitivity level): N_c = distinct cluster ids over the V and F_cons groups; x_c = distinct cluster
  ids over the F_cons groups; N_c_adj and x_c_adj the same over V and F groups; N_c_aud = distinct ids over audited groups
  (D included). Groups per text = n_crc / N_c, printed rounded UP to two decimals.
* Audit coverage = n_crc / accepted (the share of the accepted M8HI groups that the bound speaks about); dictionary-extended
  coverage = audited / accepted; both undefined when accepted = 0. D share = D / audited and Uc share = Uc / audited
  (undefined when audited = 0).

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
control reports false clears (planted groups ending Uc) and neighbours that turn W. Sensitivity to PLAUS: F_cons does not
depend on PLAUS; F, and with it the RR1 criterion F >= 1 (6.9), does (7.4: on Dec-4 merged F is 3 at PLAUS -2, 0 at -10 and
-20, 2 at -25 and 3 at -30; on dev0448 and dev1246 F is 0 at -2, -10 and -20 and 5 and 1 at -25 and -30). The value -10.0
was fixed from development data before any registered data and is listed with R10.

### 3.8 Output

`role1_truth_<kHz>.json` per frequency (keys sorted, ASCII; also written for a refused frequency, with `measured: false`, the
refusal `reasons` and the FB2 or FB3 sentence in `fb_statement`). Top-level keys, exact: `frequency_khz`, `measured`, `reasons`,
`fb_statement`, `session_manifest_sha256`, `blocks` (per block: block_id, manifest_sha256, report_sha256, outputs, valid, partial,
reasons), `inputs` (sha256 of keys, units, units sidecar, report and block manifest), `model_sha256`, `pins` (result and the
table of 3.12), `interpreter` (python, numpy, scipy), `parameters` (section 8), `rf_gate` and `rf_conformance` ({id, sha256} or
null), `gates` ({valid, grammar: {crc_ok, parsed, pass}, invariance: {ids, texts, pass}}), `counts` ({M8HI, M8LO, I}; M8HI and
M8LO each hold accepted, V, D, W, U, Uc, NF, N, audited, n_crc, n_crc_adj, F, F_cons, F_nospan, N_c, x_c, N_c_adj, x_c_adj,
N_c_aud, groups_per_text; I holds accepted; F_lo of the sentences is counts.M8LO.F_cons), `bounds` (H_g, A_g, P_g, H_c, A_c, P_c,
S_bound and d_lo, each {value, pct}; the cluster entries are null when the invariance gate failed), `coverage` ({audit,
dictionary_extended}), `shares` ({D, Uc}), `tier`, `correlation_caveat` (the CAV sentence of 6.5), `role0_audit_wording` (1.4),
`rr_result` (RR0, RR1 or RR2) and `rr_sentence` (6.9; read by LISTEN-SESSION-SPEC when the file exists), `anomalies`,
`near_fill`, `rescue` ({count, list}, 1.2), `control` (section 4), `tier_c` (4.3), `role0_gate` (4.5: per stratum M8HI, M8LO, I
the keys groups_tested, words and flagged_frames by family, groups_with_flag), `per_night` (T10), `t8` ({windows, programmes}, each a table row of T1 for T8 and T8b with n_crc, V, F_cons, H_g, A_g, P_g,
tier, windows_qualified and windows_total; null when labels_<kHz>.json is absent), `mixed_rx` ({count} or the string
"mixed_rx column absent") and `status_csv_sha256`. Also written: `status_<kHz>.csv` (the per-group table, columns as the
fixtures `status_<set>.csv`), `role1_report_<kHz>.txt` (the sentences of 6.5, 6.6 and 6.9, generated from the JSON and from
nothing else) and `role1_manifest.json` (sha256 of every output, no timestamps); the only non-deterministic output is
`runtime.json` (3.13).

### 3.9 Idle provenance

An idle group's key came from an exact match to the fixed idle message plus CRC (a verified key by another route).
It is status I, listed, excluded from audited, M8HI, M8LO and every bound; it forms the idle row wherever a stratum table is
printed (counts only), and with M8HI it is the role-1 use set M8-usable (1.2). The audit never uses provenance as evidence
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
If it fails, only the cluster-level sensitivity line is withdrawn (H_c, A_c, P_c, N_c and groups per text are not published;
the reason cluster_id_invariance is printed in T9). The group-level headline, its tier and the RR sentence do not use the
cluster id and stand; the headline sentence then carries "Cluster-level sensitivity withdrawn (cluster-id invariance failed:
<ids> ids for <texts> texts); groups of one text are not independent." This is not FB2: the frequency is measured. The line
"ids <ids>, texts <texts>" is printed in T9 on every capture. FEASIBILITY: with the masked id 108 ids for 107 texts (dev0448),
92 for 92 (dev1246), 78 for 78 (Dec-4 merged); the stage-1 id (no mask) gives 213, 173 and 100 ids for the same texts and
fails the gate on all three [PENDING DECISION R10: owner].

Evaluation order: (0) pins, interpreter, session manifest, per-block validity and constants (3.1, 3.12); (1) inputs, padding;
(2) block table and records; (3) grammar gate; (4) invariance gate; (5) statuses with localisation; (6) planted control;
(7) counts, bounds, tier, sentences, RR; (8) Tier C (4.3); (9) role-0 codec gate (4.5). A failure at step n skips the steps
that need its output and prints its FB statement; steps 8 and 9 never change a count.

### 3.12 Pins, interpreter and schedule (contract C-3; finding F17)

The audit imports `scripts/group_text_keys.py` (TextModel, ACCEPT_MARGIN) and `scripts/group_key_audit.py` (MODE_POSITIONS,
KEYED, SPACER, group_words, unmask, decode_trace, TRACED) and runs `work/evs_traced/EVS_dec_traced`. Before it reads any
block it recomputes the sha256 of every file of the hard-pin table of ANALYSIS-SPEC 6.5 (verified 2026-12-05) and refuses
(reason `pin_mismatch`) on any difference between a file and (a) the table below or (b) the `pins` of the report.json of any
block of the session. The table of ANALYSIS-SPEC 6.5 is the single source; this one is its copy at this revision, and the
freeze commit regenerates both from one script (1.5); if they ever differ, ANALYSIS-SPEC 6.5 governs and this table is
corrected in the same commit.

| file | sha256 | role here |
|---|---|---|
| scripts/group_text_keys.py | 104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e | imported: TextModel (3.7), ACCEPT_MARGIN (asserted 5.0) |
| scripts/group_key_audit.py | 595ec3b2c2965a975f1bb3e0a1ea10c1504ab3dd9dcdb22672aafd328918c2f6 | imported: stream builders and decode_trace (4.3, 4.5) |
| work/evs_traced/EVS_dec_traced | 7d3027dbee47b36ac668b0adadbdf449086929be3055db3a0461df1b06f834ce | run: the traced decoder (4.3, 4.5) |
| models/kcbs-text-keys-v1.npz | a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321 | loaded: localisation (3.7) |
| scripts/group_store.py | 43d2658100adfe4e7a715f9b4253d497ffea2796f53cf16fd9625aa6f8dade55 | pin only: produced the replay keys |
| scripts/keyed_listen.py | 6572edd3eabed863379211e28a82b24bf550a7f40e6efd6e665360a22e60d6a7 | pin only: the receiver whose stream 4.3 mirrors |
| examples/dec05/m1-capture/mode_mix.py | 74d2c14ec72fcea1abd5f0d52adccfdbd989a8c6b7535cddd91a103240d522f3 | pin only: labels of the replay output |

`examples/dec05/m1-capture/receiver_m8.py` (the wrapper of 1.5) is a new file: its sha256 is added to this table, to the
table of ANALYSIS-SPEC 6.5, to LISTEN-SESSION-SPEC 3.1 and to `pins.json` by the script that regenerates the tables at the
freeze commit; until it is there `--rf-gate gated` is refused. Interpreter: `work/venv311/bin/python`, Python 3.11 (major and
minor), numpy 1.26.4 and scipy 1.13.1 (the interpreter pin of ANALYSIS-SPEC R8; reason `interpreter_mismatch`). Determinism
is as in ANALYSIS-SPEC 6.3: no random number except the seeded generators of 4.1 and 4.2, PYTHONHASHSEED=0,
OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1, all iteration over sorted keys. Schedule (contract C-11): the audit
runs after the analysis outputs of every block of the session exist, hence after the recorders of those blocks have
stopped, under `nice -n 10` with at most 2 heavy processes; its outputs are a few MB per frequency (the status table is about
75 bytes per group), so it needs no free-disk refusal of its own.

### 3.13 Entry point

`work/venv311/bin/python examples/dec05/m1-capture/role1_audit.py --session-manifest
examples/dec05/m1-capture/results/session/session-manifest.json --out-root OUTROOT --out ROLE1OUT [--rf-gate
as_built|gated [--conformance-test ID --conformance-sha SHA]] [--jobs 1|2]`. Inputs: the session manifest, the committed
block manifests it names and the replay output trees `OUTROOT/<block_id>/` (3.1); the ANALYSIS driver is run with
`--out OUTROOT/<block_id>`. There is no option that selects frequencies or blocks (as ANALYSIS-SPEC 6.1 has none): the
frequencies are those of the block reports. `--rf-gate` defaults to as_built; gated needs the conformance test id and sha256
and a receiver_m8.py row in the pin table (3.12). Outputs in ROLE1OUT: `role1_truth_<kHz>.json`, `status_<kHz>.csv`,
`role1_report_<kHz>.txt` and `role1_manifest.json` (3.8) and `runtime.json`. Exit code 0 when the audit ran for every
frequency (a frequency that is not measured is still a normal result), 2 for a refusal before any frequency ran (pins,
interpreter, session manifest; the only output is `role1_refusal.json` {reasons: [str]} in ROLE1OUT), 3 for an internal error.
The self-test mode `role1_audit.py --selftest FIXTUREDIR` reads the fixtures of 7.0 (inputs_<set>.csv and modes_<set>.csv),
regenerates status_<set>.csv (all columns) and the rows of 7.1 and 7.3 and compares them exactly (TS10, TS9); it writes nothing
under results/.

## 4. Controls and diagnostics

### 4.1 Planted-error control (mandatory, per frequency)

Copy the keys; `rng = numpy.random.default_rng(20261205)`:

1. S = the list (Python ints) of row indices i of the counter-sorted keys table with accepted[i] and choice[i] == 0, not
   idle and margin8[i] >= 5.0 (M8HI only; idle groups are not plantable), in ascending order; `order =
   rng.permutation(S)`.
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
   unique repair; expected 0, printed, and not a failure by itself, step 6), to Uc, to U, to NF, to D, to N.
5. d_hat = flagged conservative / planted; d_lo = Clopper-Pearson one-sided 95 % lower bound
   (`scipy.stats.beta.ppf(0.05, k, n - k + 1)`, 0 if k = 0) with k = flagged conservative, n = planted.
6. Control failure: any planted group left V or D. Then the audit is invalid on this capture (FB3) and no bound is
   published. A neighbour-became-W count above 0 is reported, not a failure.

FEASIBILITY (7.3): 161 of 180 planted flagged over three sets, 0 left V or D, 0 ended Uc, 19 ended N (blind), 0
neighbours became W; d_lo 89.88 %, 87.59 %, 65.96 %.

### 4.2 Shuffled-key unit test (not part of the capture report)

Pairing recipe: `rng = numpy.random.default_rng(20261205)`; S as in 4.1 step 1; `order = rng.permutation(S)`; for k = 0, 2,
4, ... swap `ks` between the groups at order[k] and order[k+1], skipping a pair whose two keys are equal (an odd last group is
not swapped); re-run the audit; expect zero V and zero D among the swapped groups (a swapped key is wrong in every byte
that differs, so a V or D result would be a false pass). FEASIBILITY (fixture `shuffle_test.json`): 1162, 610 and 494
groups swapped on dev0448, dev1246 and Dec-4 merged; afterwards 0 V and 0 D among them (dev0448 1158 N and 4 U, dev1246
610 N, Dec-4 merged 492 N and 2 U). Part of the stage-2 test suite (TS22).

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
for M8LO groups; "tested" means at least 3 role-1 words of the family (the condition of the flag rule). The rate among V
is the false-alarm rate; flagged-among-N is the only new information the gate gives about unaudited groups.

Pre-fixed withdrawal rule (tests premise P1 on the registered capture). Per capture, frequency and family let n =
M8HI V groups tested and k = those codec-flagged. If n < 100 the report prints "P1 not tested for <family> (n = <n>)": the
premise is neither supported nor withdrawn, and the P1 clause of 6.5 says so. If n >= 100 and 50 k > n (a V-group false-alarm
rate above 2.0 percent), then P1 is not supported on this capture: FB4 applies and the P1 sentence of 6.5 (the one that names
bytes 12-15) is withdrawn. Reference (FEASIBILITY, `tierc_summary.json` and `derived.json`): ACELP right key 3 of 759 M8HI V
groups flagged (0.40 %; per set 2 of 179 = 1.12 %, 0 of 295, 1 of 285 = 0.36 %); TCX20 0 of 825. If P1 failed for all groups,
ACELP would flag about 30.70 to 32.20 % of V groups (wrong column 6 30.70 %, wrong `ks[13]` 32.20 %; per-group seeded draws,
`tierc_power.json`). Operating characteristics of the rule (binomial, rounded UP, `derived.json`): at a true rate of 0.4 %
the false-withdrawal probability is 0.78 % at n = 100, 0.03 % at n = 300 and 0.01 % at n = 759; at 2 % it is 32.34 %, 39.37 %
and 45.06 %; at 5 % it is 88.18 %, 99.35 % and 100.00 % (exactly 99.9986 %); if a fraction f of the tested groups violated P1 the
2.0 percent limit is crossed at f = 5.05 % [PENDING DECISION R10: owner]. The rule withdraws a sentence only; it never
changes a count.

### 4.4 Tier D reference labels (optional)

Only if a reference stream is aligned for the capture (`examples/dec05/reflabel`, run exactly as its README states):
report agree and disagree counts for `ks[11], ks[12]` per frequency. No bound, no wording beyond the counts
[PENDING DECISION R9: owner].

### 4.5 Role-0 transform codec gate (protocol section 7 codec-gate audit; report only) [PENDING DECISION X1: owner]

Protocol section 7: "in transform groups, the exact TCX20/HQ termination checks on role-0 frames test `ks[0..10]` directly, per
group, no latency - run as an audit". The deliverable is owned by this spec (ANALYSIS-SPEC 3.6 points here; contract C-9).
Per frequency, for every live-accepted group (M8HI, M8LO and the idle row I) that holds at least one TCX20 (mode byte
0xFC-0xFF) or HQ (0xF8-0xFB) role-0 word (role 0 = word index mod 4 equal to 0; mode bytes read from `du` with
MODE_POSITIONS): build the stream of `group_key_audit.role0_flags` for the stored key (role-0 words unmasked with
`ks[0..10]`, every other slot erased, four erased spacer slots), decode it with `decode_trace` of the pinned traced decoder
in ONE call per group with no state shared with any other group or candidate (the stream of the replay's isolated audit,
ANALYSIS-SPEC 3.6), and count the frames the decoder flags (bfi or BER_detect nonzero). BER_detect is set by the TCX
arithmetic-coder and HQ envelope and lattice checks of the decoder (`arith_coder_dec.c`, `ACcontextMapping_dec.c`,
`hq_env_dec.c`, `hq_lr_dec.c` of the EVS source; grep of `work/ref/evs/src/c-code/lib_dec`), which are the termination
checks of the protocol. Flagged frames are counted by the family of the frame from its mode byte: TCX20, HQ, ACELP, other
and other_e8_f7 (modes 0xE8-0xF7: class other of `mode_mix`, transform class of `frame_policy.mode_class`; contract C-6).

Report (T11), per stratum (M8HI, M8LO, I): groups tested, TCX20 and HQ role-0 words decoded, flagged frames by family,
groups with at least one flagged frame. Nothing here is a bound and nothing changes a count, a status, a tier or RR.
Expected result: zero flagged frames in every row, because an accepted group passed the same decoder call during
acceptance (the top candidate must have zero flags, rule LA). A nonzero count is printed in T9 as anomaly
`codec_audit_mismatch` with the counters (the stored key, the decoder or the pins differ from the replay's run) and is not
a failure of the audit. What the gate adds is the exposure of the audit, the number of transform role-0 words it decoded
under the keys as used. What it can see is limited and measured on development data (7.5): a wrong byte of `ks[0..10]` is
flagged on TCX20 or HQ role-0 words for some key bytes and never for others, so a clean result says nothing about the bytes
it does not see.

## 5. Statistics

* Exact one-sided 95 % upper bound u(x, n) = 1 if x >= n else `scipy.stats.beta.ppf(0.95, x + 1, n - x)`; no bound is printed
  when n = 0.
* Headline (M8HI, per capture and frequency, GROUP level): H_g = u(F_cons, n_crc) on the CRC population V + F_cons (3.6). The
  population is V plus failing groups only: a D group never enters it and no group enters it because a dictionary matched
  (D2, R2). The unit is the group because a key error is a per-group event (each group has its own key; Mythos reply Q2). The
  bound covers the CRC-checked groups only, V and failing groups (the n_crc groups of the accepted M8HI groups, printed as the
  audit coverage n_crc / accepted); the groups the audit did not reach (status N) and the dictionary-confirmed groups (D) are
  outside it, and they are exactly the groups in which a wrong key can hide, so the coverage is printed beside every bound and
  decides the tier (6.4).
* Printed beside the headline, always all of them: the adjudicated bound A_g = u(F, n_crc_adj); the supplementary bound P_g =
  u(F_cons, audited), which includes D and is never quoted without the D share; the audit coverage and the dictionary-extended
  coverage; the D share and the Uc share of audited groups; the tier; and the correlation caveat CAV (5.1, fixed text in 6.5).
* Cluster-level sensitivity line: H_c = u(x_c, N_c), A_c = u(x_c_adj, N_c_adj), P_c = u(x_c, N_c_aud) over the distinct carousel
  texts (3.3). It guards against a systematic grammar or reassembly fault that would repeat across the groups of one text. It
  is printed beside the headline and is not a tier input and not an RR input; the invariance gate (3.11) withdraws it alone.
* S-bound (supplementary, coverage-free): `u(F_cons, accepted_M8HI) / d_lo`, d_lo from 4.1 (unrounded); joint confidence
  >= 90 % (two 95 % one-sided pieces). It covers wrong keys of the planted kinds that fell into N, and it is group
  level. It assumes that real wrong keys are detected at the planted rate d_lo. Planted keys are random in bytes 12-15
  and drawn uniformly over M8HI; real solver errors are LM-plausible alternatives and not uniform (the planted groups include
  baseline-N groups: 6, 2 and 9 of 60 on the three development sets). The S-bound may not be quoted without this
  sentence.
* M8LO carries counts only: no bound, no tier, no S-bound. The idle row I carries counts only.
* Unit: per capture and frequency; all nights of the capture are in one audit call (3.1). Bounds are never pooled across
  frequencies or captures. Per-night counts are a companion (T10) and carry no bound; N_c is counted once, over the whole
  capture.
* Rounding: counts as integers; every printed percentage is rounded UP to two decimals (D11); tests use the unrounded
  value (the tier coverage test is made in integers, 6.4). For a lower bound (d_lo) and for coverage the printed value can
  therefore exceed the exact one by up to 0.01 percentage points; the S-bound is computed from the unrounded d_lo.
* Zero-failure table (rounded UP, fixture `zero_failure.json`; the function is the same at group and at text level): n = 58, 59,
  99, 149, 298, 299, 598 give 5.04, 4.96, 2.99, 2.00, 1.01, 1.00, 0.50 percent; n = 78, 92, 105 give 3.77, 3.21, 2.82 percent
  (the floors of the cluster line on the development carousel sizes); one failing group (or text) at n = 59, 78, 92, 105, 299
  gives 7.79, 5.94, 5.06, 4.44, 1.58 percent.
* The group unit assumes that a key error is a per-group event, which is what the claim is about; it does not assume that the
  evidence of groups of one text is independent (it is not: 5.1). The cluster line assumes that clusters are independent and that
  failures are a function of the text; neither is proven (section 10).

### 5.1 Group-level thresholds and the correlation caveat

Thresholds. The tier thresholds are group counts: 299 and 59 are the smallest n_crc whose zero-failure one-sided 95 % bounds are
1.00 % (u(0, 299), 1.01 % at 298) and 4.96 % (u(0, 59), 5.04 % at 58); 0.80 is the coverage floor. Smallest counts for other
zero-failure bounds: 99 for 3 %, 149 for 2 %, 598 for 0.5 %. The numbers are those of revision 1, where they counted texts
(change log in section 0): the counted unit changed, no threshold was lowered, and nothing was set after seeing registered
data. The change is the numbered amendment R1 of section 11, committed with the freeze before any registered block is
analysed. It records that the cluster-level bounded tier (N_c >= 299) was unreachable on a carousel of about 80 to 105 texts
(zero-failure floor 2.82 to 3.77 %) and that the stage-1 reviewer found it.

Correlation caveat CAV (printed beside every group-level bound; fixed text in 6.5). The groups of one text share a record and
are not independent evidence: on the development rows the CRC population holds 9.37, 6.03 and 3.76 groups per text (dev0448,
dev1246, Dec-4 merged). The group-level bound counts them as separate trials and is therefore the optimistic reading when
failures follow the text; the cluster line counts each text once and is the pessimistic reading when failures are per
group. The audit cannot tell which holds; the report prints both and the correlation caveat, and claims neither as the
truth. FEASIBILITY (fixtures `regression.json`, `derived.json`): H_g is 0.86 to 1.07 % on the two lossless rows and 2.63 % on
the Dec-4 merged pair, against H_c of 4.44, 5.06 and 7.86 %. Why the headline is still the group level: the receiver decodes each
group with its own key, so a role-1 error costs one group, and a text-level headline would be a bound on a carousel of at most
about 105 items whatever the capture length.

## 6. The published report

### 6.1 Population

Per capture and frequency (kHz), per stratum M8HI and M8LO, from section 3 counts. Idle groups are listed apart (row I, counts
only). Every bound speaks about the CRC-checked groups of M8HI only (3.6, section 5). Dev data never appear in this report except in
the fixed-label feasibility sentence of rule W7.

### 6.2 Table T1 (fields, every frequency, both strata)

accepted; V; D; W; U; Uc; NF; N; I (once per frequency); audited; n_crc; coverage (CRC), the audit coverage n_crc / accepted;
coverage (audited); D share; Uc share; F; F_cons; F_nospan; groups per text (n_crc / N_c, rounded UP to two decimals); N_c; x_c;
N_c_adj; x_c_adj; N_c_aud; and, for M8HI only: the headline bound H_g, the adjudicated bound A_g, the supplementary bound P_g,
the cluster-level sensitivity line (H_c, A_c, P_c; not printed when the invariance gate failed), the S-bound with its
assumption sentence (section 5), the tier (6.4) and the correlation caveat CAV (6.5). H_g is the headline; no other bound is
called the headline.

### 6.3 Companions (all required)

* T2 Localisation: for each W, the column, changed bytes, plausibility gain and CRC-valid repair count; a histogram
  over bytes 0..15; the NF near-fill list with the differing byte positions (a near-fill failure whose differing bytes
  lie in columns 0-5 is also listed as "role-0 key suspect"); the rescue list of 1.2 (every row with choice > 0 and margin5 >=
  ACCEPT_MARGIN: counter, choice, margin5, margin8, accepted flag as written) and the rescue count (key `rescue`); the F_nospan
  groups (3.4); anomalies (a V group with a near-fill block).
* T3 Exposure: the role-1 ACELP fill words (mode byte 0x50-0x9f, role-1 words = word index mod 4 equal to 1)
  counted from the mode bytes of `du` (MODE_POSITIONS of `scripts/group_key_audit.py`), by stratum (M8HI, M8LO, idle)
  and status, over every accepted group; the share of M8HI words in V or D groups; the M8LO words as a share of all
  role-1 fill words (what the receiver as built uses beyond RF), with the M8LO status counts; the role-2 and role-3 ACELP words
  (word index mod 4 equal to 2 or 3, mode byte 0x50-0x9f) of M8LO and idle groups, which are the upper bound of the solved
  slots that rule RF conceals (the solved set itself depends on the v3 solver and its gate and is not computed here); committer
  words if the committer is on (default off).
* T4 Representativeness: audited versus not audited among accepted M8HI groups, by 30-minute block (blocks anchored at
  the capture start, UTC: block k covers [t0 + 30 k minutes, t0 + 30 (k + 1) minutes) with t0 the start of the earliest
  block of the frequency in the manifest and the group time T(c) of 3.1) and by M8 band [5,10), [10,20), [20, inf);
  counts only, no test.
* T5 Replay versus batch diff: if both key sets exist, the groups where any key byte differs and the status of each
  under each key (as `causal_vs_batch.json`).
* T6 Planted-error control (4.1) with the neighbour-became-W count, and the shuffled-key unit-test status.
* T7 Tier C table and the withdrawal check (4.3), with the lines "P1 not tested" where n < 100; Tier D (4.4) if run.
* T8 Music-programme subset: T1 restricted to M8HI groups whose three phases lie inside the windows of the music row
  of ANALYSIS-SPEC 4.4 (the three music labels together in `labels_<kHz>.json`, registered in plan section 3), non-edge
  windows only (ANALYSIS-SPEC 1.4 excludes edge windows from every row); the tier wording applies to the subset on its
  own n_crc and coverage, and carries the caption of ANALYSIS-SPEC A4, "conditional on being recognised as music"
  [PENDING DECISION A4: Mythos]. T8b is the same table restricted to the windows inside programmes of `labels_<kHz>.json` (the
  rows of its `programmes` key; plan section 3 and protocol section 6 count programmes, runs of at least 2 same-label windows,
  not single windows). The M1 music sentence reads T8b, T8 is printed beside it, and both carry the number of qualified windows
  against the number of music windows (the label wording of Mythos reply, extras); the figure of a subset is bounded or partial on
  its own n_crc and audit coverage by the tiers of 6.4, and is not measured when `labels_<kHz>.json` is absent.
* T9 Gates, records and inputs: record states (crc_ok, crc_fail, incomplete), grammar gate numbers (3.10), the
  invariance line "ids <ids>, texts <texts>" (3.11), the parameter table, the pin-table result and interpreter versions (3.12),
  the session manifest sha256 and the per-block table, input hashes, anomalies (including `codec_audit_mismatch`, 4.5),
  conflicts, the prov versus margin8 check, the rescue count, the mixed-receiver count (1.2) and the field
  `role0_audit_wording` (1.4, contract C-10).
* T10 Per-night companion (no bound): per frequency and per night (the UTC date of the start of the manifest block
  that contains the group time T(c)): blocks, accepted M8HI, V, D, W, U, Uc, NF, N, n_crc, the clusters seen that night and
  the clusters first seen that night (in date order). It shows whether a different night carries different texts. N_c
  is not additive over nights and nothing here is a bound.
* T11 Role-0 transform codec gate (4.5): per stratum (M8HI, M8LO, I), groups tested, TCX20 and HQ role-0 words decoded,
  flagged frames by family (TCX20, HQ, ACELP, other, other_e8_f7) and groups with a flagged frame. Report only.

### 6.4 Tiers

Evaluated on M8HI, per capture and frequency, and separately for the music subset (T8), on the group count n_crc and the audit
coverage n_crc / accepted (3.6), tested on unrounded values and in integers (coverage >= 0.80 iff 5 n_crc >= 4 accepted)
[PENDING DECISION R1: owner].

* Bounded: n_crc >= 299 and coverage >= 0.80.
* Partial: 59 <= n_crc <= 298, or n_crc >= 299 with coverage < 0.80.
* Not measured on this capture: n_crc < 59 (this includes accepted = 0); or the planted control failed or is incomplete (FB3); or
  inputs missing, invalid or inconsistent, or grammar-unverified (FB2).

A failed cluster-invariance gate is not a reason for any tier: it withdraws the cluster-level sensitivity line only (3.11).
The tier names the wording permitted; it does not decide a pass. Bounded and partial permit the sentence of 6.5 with the
tier clause shown there; not measured permits only FB2 or FB3. The edge cases (59 and 58, 299 and 298, coverage exactly 0.80,
coverage printed as 80.00 while below 0.80, accepted = 0) are fixture `derived.json` key `tier_edge_cases` and test TS3.

### 6.5 Required headline sentences (fill the fields; do not rephrase the limits)

The report prints, per frequency and in this order, the sentences below. Fields are in angle brackets; the text outside them is
fixed. The generator (stage 2) takes the templates from this section and the field values from `role1_truth_<kHz>.json`
and from nothing else (TS20). Names of the sentences: HL1 and HL2 (headline), CAV and SENS (correlation caveat and sensitivity
line), DICT, TIER, RFS, P1S and END.

* HL1: "Role-1 key bytes 12-15, <freq> kHz, capture <id> (<nights> night(s), <n_blocks> block(s)): of <n_acc> accepted groups with M8 >=
  5.0 (M8HI), <n_crc> (<cov> %) were checked by the record CRC (audit coverage): <V> CRC-verified and <F_cons> failing (<F> if groups
  cleared by attribution are not counted)."
* HL2: "One-sided 95 % upper bound on the failing fraction of the checked groups: <H_g> % (<A_g> % with the adjudicated count); the
  bound speaks about CRC-checked groups only."
* CAV: "Groups of one carousel text are not independent evidence: the <n_crc> checked groups hold <N_c> distinct texts (<gpt> groups
  per text), so this bound counts repeats of a text as separate trials."
* SENS: "Cluster-level sensitivity: <H_c> % over <N_c> texts (<A_c> % with the adjudicated count)."
* SENS_withdrawn (used instead of CAV and SENS when the invariance gate 3.11 failed): "Cluster-level sensitivity withdrawn
  (cluster-id invariance failed: <ids> ids for <texts> texts); groups of one text are not independent."
* DICT: "Groups confirmed only by the dictionary, which are not part of these bounds: <D> (<Dshare> % of the <n_aud> audited groups);
  groups cleared by attribution and counted as failing in the conservative count: <Uc> (<Ucshare> % of audited)."
* TIER: bounded: "Tier: bounded (299 or more checked groups and audit coverage of at least 0.80)." partial: "Tier: partial (59 to 298
  checked groups, or audit coverage below 0.80)."
* RFS: the RF sentence below.
* P1S: "This CRC-verifies the 16-byte key of the <V> verified groups, which contains bytes 12-15." If no family has n >= 100
  (4.3) it is followed by "The premise that bytes 11-15 of the text key mask role-1 j0..j4 was not tested on this capture (fewer
  than 100 codec-testable CRC-verified groups)." If a family has n >= 100 and 50 k > n, FB4 applies and the sentence is
  withdrawn.
* END: "It does not verify unchecked groups, the M8 < 5.0 stratum (M8LO), the hidden role-1 bytes or audio quality. Accepted means
  that the top candidate passed the isolated per-candidate role-0 audit and the margin test (rule LA); the 0.17 percent bound of
  protocol section 7 belongs to the batch harness and is not claimed for this gate (wording in T9)."

RF sentence, chosen by the field rf_gate (command line `--rf-gate as_built|gated`, default as_built; gated requires the
stage-2 conformance test of rule RF to have passed, with its id and sha256 printed):

* as_built: "The shipped receiver as built applies role-1 fill to every accepted group, including <n_lo> role-1 fill words (<s_lo> %
  of <n_all>) taken from the <g_lo> accepted M8LO groups, where the audit found <F_lo> failing of <n_crc_lo> CRC-checked groups;
  those words, and the role-2 and role-3 solved slots of those groups, are outside these bounds."
* gated: "The receiver applies role-1 fill and role-2 and role-3 solved slots only in M8-usable groups (M8HI and idle; rule RF;
  conformance test <id>, sha256 <sha>); the <n_lo> role-1 fill words of the <g_lo> M8LO groups are concealed."

### 6.6 Fallback statements (fixed text, used verbatim)

* FB1 (F_cons > 0): "The audit found <F_cons> failing group(s) (<F> counting only groups not cleared by attribution) at <freq> kHz[,
  in <x_c> text(s)]. The bound above is the statement; no reading of it as error-free is permitted." The bracket is omitted when
  the cluster-level line is withdrawn.
* FB2 (not measured: tier not measured, report invalid, margin8 or units missing, zero accepted, no complete record,
  grammar-unverified): "Role-1 key bytes 12-15 were not measured on this capture at <freq> kHz (reason: <reason>). The only
  protection that protocol section 7 asks for is the full eight-column margin M8 >= 5.0, which is a filter and not a measurement,
  and the receiver as built <applies it to role-1 fill and to role-2 and role-3 solved slots only in M8-usable groups|does not
  apply it to role-1 fill or to role-2 and role-3 solved slots>. Any claim about role-1 accuracy rests on development data only
  and cannot bound this capture." Reasons per frequency are the fixed words valid_false, partial, constants_mismatch,
  block_not_in_manifest, manifest_mismatch, margin8_missing, units_incomplete, counter_overlap, zero_accepted, no_crc_ok_record,
  grammar_unverified, tier_not_measured. A refusal of the whole run (pin_mismatch, interpreter_mismatch, session manifest missing
  or malformed) ends with exit code 2 and writes `role1_refusal.json` {reasons} only (3.13). A failed invariance gate is not an
  FB2 reason (3.11).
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
* W3 Every bound is accompanied by the audit coverage, the correlation caveat CAV, the D share and the Uc share of audited, the
  tier and, unless withdrawn, the cluster-level line. The S-bound is never quoted without its assumption sentence (section 5).
* W4 No pooling across frequencies or captures, or across strata; no extrapolation from audited to unaudited groups or
  from M8HI to M8LO or to other frequencies. Per-night counts (T10) never carry a bound.
* W5 The margin and the two-receiver agreement are never called independent evidence. Uc and W are not independent of
  the language model.
* W6 The conservative count F_cons is the headline count and F is printed beside it; the two are always both printed.
* W7 Development numbers (section 7) may only appear in a sentence that begins "Feasibility on development data
  (not evidence for this capture):".
* W8 The report states a pass, a ceiling or "default-on is supported" only through the fixed RR sentence of 6.9
  [PENDING DECISION R3: owner]; without an approved RR it states none of them.
* W9 A bound is said to cover "checked groups" (the CRC population n_crc of 3.6); "audited groups" is reserved for the larger set
  of 3.4 that includes D; the phrases "of all accepted groups" and "of all groups" are forbidden for a bound.
* W10 The 0.17 percent bound of protocol section 7 is never quoted without the batch-harness wording of 1.4 (contract C-10).
* W11 RR is a report sentence only: no sentence says that the audit or RR changes the receiver, the policy table or a LISTEN arm
  (contract C-8).

### 6.8 What to expect, and the runtime budget (not a forecast)

Expected coverage, n_crc and N_c (FEASIBILITY, fixtures `regression.json`, `loss_sim.json`): the carousel of the development
data holds about 80 to 105 texts, so N_c between 78 and 105 is the expected range if the registered carousel is as fixed, and
the zero-failure floors of the cluster line are then 3.77 % (78), 3.21 % (92) and 2.82 % (105). At group level the tier follows
n_crc and coverage: CRC coverage on the lossless development rows is 84.53 % (dev0448, n_crc 983) and 90.82 % (dev1246, 554), both
bounded, and on the real two-receiver Dec-4 merged pair 59.20 % (293), partial. Loss-simulation outcomes (M8HI population,
group drop after keying; the five trials per scenario give ranges; the tier is the group-level tier of 6.4, computed per trial):

| Scenario (dev0448 / dev1246) | CRC coverage % | n_crc | N_c | Tier (group level) |
|---|---|---|---|---|
| no loss | 84.53 / 90.82 | 983 / 554 | 105 / 92 | bounded / bounded |
| iid keep 0.67 | 41.27-43.98 / 41.18-47.83 | 314-347 / 159-198 | 79-85 / 46-63 | partial / partial |
| iid keep 0.45 | 11.03-23.96 / 14.01-26.74 | 56-126 / 36-73 | 24-41 / 13-27 | not measured or partial / not measured or partial |
| bursty (mean bad run 20 groups) keep 0.67 | 80.36-82.83 / 84.49-89.02 | 536-733 / 288-397 | 96-105 / 81-89 | bounded / bounded or partial |
| bursty keep 0.45 | 71.56-76.20 / 81.37-85.32 | 327-452 / 227-308 | 84-101 / 63-79 | partial / bounded or partial |

Realism note. The simulation removes keyed groups after the key is solved: records then lose blocks, CRC-verified groups turn
dictionary-confirmed, and dictionary-confirmed groups make up 30 to 57 percent of audited groups (iid keep 0.67 and 0.45)
against 3.25 and 3.99 percent without loss. Real loss removes units before keying, so the surviving accepted groups are those
that kept all three units, and loss in radio reception comes in runs (fades), which the bursty rows imitate. The only
real-loss data point (Dec-4 merged, two receivers, CRC coverage 59.20 %, n_crc 293, N_c 78) lies between the lossless and the
iid keep 0.67 rows. The registered capture's loss pattern is unmeasured, so a bounded tier is reachable only with low or bursty
loss (n_crc >= 299 and coverage >= 0.80), and an n_crc below 59 (tier not measured) is the expected outcome under heavy iid-like
loss. A bounded tier at group level is not a text-level bound: the cluster line stays at 2.82 to 3.77 percent or above on a
carousel of this size (5.1). The thresholds of D7 are not tuned to these outcomes.

Runtime budget (monitoring figure, not a gate): the audit with its planted control completes within 2 minutes per
frequency for up to 10,000 accepted groups when the real audit has at most 100 localisation pairs (one pair = one
failing record x one suspect group; 8 columns x 65,535 candidate values, vectorised over the candidate values), plus
0.45 s for each further pair. The cost outside localisation is linear in the number of groups; the grammar gate (3.10)
runs before localisation and so caps the number of pairs. The Tier C gate (4.3) and the role-0 gate (4.5) add one decoder call
per accepted group each (a few seconds per thousand groups). FEASIBILITY (`runtime.json`, `control.json`): audit 0.65 s
(dev1246, 679 groups, 2 pairs), 1.8 s (Dec-4 merged, 5 pairs), 3.26 s (dev0448, 1319 groups); planted control 28.4 s
(67 pairs, Dec-4 merged), 33.1 s (85 pairs, dev1246), 0.39 to 0.42 s per pair; role-0 gate 9 s (dev0448), 5 s (dev1246), 5 s
(Dec-4 merged); on a 4-core shared host, one core.

### 6.9 Pre-committed read-out rule RR [PENDING DECISION R3: owner]

Applied mechanically per capture and frequency after the gates; the first line that matches is the result and is
printed as one fixed sentence under the headline. Thresholds are fixed here and may be changed only by a numbered
amendment before the first registered block is analysed. The cluster-level line does not enter RR.

* RR0 If the frequency is not measured (FB2 or FB3, tier not measured, invalid report): "Role-1 accuracy was not
  measured at <freq> kHz; the policy table for role-1 fill is unchanged and its accuracy is reported as not measured."
  (Protocol section 7 asks that accuracy be reported separately; it does not make fill depend on this audit.)
* RR1 Else if F >= 1 (an adjudicated failure W, U or NF among M8HI groups), or H_g > 2.00 percent (unrounded 0.02), or
  FB4 applies: "Role-1 fill from M8HI groups ships switched off at <freq> kHz (rule RR1, reason: <reason>) until the
  owner amends the rule by a numbered amendment." The reason is the fixed word F_ge_1, Hg_above_2pct or FB4 (the first
  that applies in this order).
* RR2 Else: "The audit does not contradict default-on role-1 fill from M8HI groups at <freq> kHz: F = <F>, H_g = <h> %
  over <n_crc> groups (tier <tier>). This is not a bound-based pass."

RR is a report sentence only (contract C-8) [PENDING DECISION X4: owner]: it does not change the policy table of protocol
section 1, the receiver or any LISTEN arm until the owner amends the protocol; LISTEN arm S plays role-1 fill in M8-usable
groups whatever RR says (LISTEN-SESSION-SPEC reads `rr_result` and `rr_sentence` from `role1_truth_<kHz>.json` for its own
report only). The audit can only switch role-1 fill off, never on. RR covers role-1 fill under rule RF; while rf_gate is
as_built the RR sentence is followed by the RFS sentence of 6.5. FEASIBILITY applied to the development rows (`derived.json`,
`r3_rule_options_on_dev_rows`): dev0448 RR2 (H_g 1.07 %), dev1246 RR2 (0.86 %), Dec-4 merged RR1 (H_g 2.63 %, F = 0, reason
Hg_above_2pct: the three Uc groups sit beside two M8LO W groups). The options are in section 11, R3.

### 6.10 Test list (stage 2 implements these in `examples/dec05/m1-capture/test_role1_audit.py`; none is run in this revision)

Fixture tests read only the committed fixtures of 7.0; tests marked D need development data (`work/devsets`, gitignored, and the
merged Dec-4 transport) and are run by the orchestrator, not by the self-test. Pass = exact equality unless stated.

| Id | What is tested | Expected |
|---|---|---|
| TS1 | Rounding D11: ceil(v x 10000 - 1e-9) / 100 on 0.0107, 0.01, 0.0100000000000001, 0.01000001, 1e-12, 0.99999, 1.0 | 1.07, 1.00, 1.00 (the 1e-9 slack), 1.01, 0.01, 100.00, 100.00; tests use the unrounded value |
| TS2 | Bound u(x, n): fixture `zero_failure.json` rows (n = 58, 59, 99, 149, 298, 299, 598; x = 0 and 1); x >= n gives 1; n = 0 prints no bound | the fixture values, rounded UP |
| TS3 | Group-level tiers: every row of `derived.json` key `tier_edge_cases` (accepted = 0; 58 and 59; 298 and 299; (299, 373) bounded and (299, 374) partial; coverage exactly 0.80 at (1000, 1250); (79999, 100000) printed 80.00 and partial); tier by integer test 5 n_crc >= 4 accepted | the fixture tiers; a failed invariance gate changes no tier |
| TS4 | Block table and record parser: header rule, L and nb, fully inside, incomplete, CRC state, cluster id with bit 7 of record byte 0 masked (0x05 and 0x85 give one id), seed block rule | per-record states and ids of `regression.json` |
| TS5 | Status precedence on synthetic keys: I before V; V; W; Uc; U; NF before D; D; N; a V group with a near-fill block stays V and is listed as an anomaly | each case gets its status; the anomaly is listed |
| TS6 | Audited and F_nospan: a synthetic failing group that owns only the partial last block of every failing record containing it | stays in x and n_crc, counted in F_nospan, listed in T2; V groups all have a fully inside block |
| TS7 | Localisation: W iff exactly one plausible CRC-valid repair; L and nb fixed; PLAUS -10; sensitivity at -2, -20, -25, -30 | fixture `plaus_sensitivity.json`; F_cons independent of PLAUS |
| TS8 | Grammar gate (crc_ok 29 and 30; 90 percent boundary) and invariance gate (ratio 1.10 boundary); a failed invariance gate withdraws only H_c, A_c, P_c, N_c and groups per text | gate verdicts; headline, tier and RR unchanged; SENS_withdrawn printed; the frequency is measured |
| TS9 | Planted control (7.3): seed 20261205, population accepted AND choice 0, not idle, margin8 >= 5.0, spacing > 4, 60 planted, kinds, collateral, d_lo, S-bound; FB3 when a planted group stays V or D; FB3 incomplete below 30 | `control.json` rows; the FB3 texts |
| TS10 | Regression (7.1): all columns of `status_<set>.csv` from `inputs_<set>.csv` and `modes_<set>.csv`; the counts, bounds and tiers of 7.1 | exact (repair_gain after %.3f) |
| TS11 | Idle row: a synthetic idle group (margin8 = +inf) is status I, in no stratum, never planted, listed in the I row; M8-usable = M8HI + I | counts |
| TS12 | Rescue rule LA: rows with choice > 0 and margin5 >= 5.0, with accepted true or false, go to `rescue` and to no stratum; accepted rows with choice > 0 are not audited | the `rescue` list and counts |
| TS13 | Pins: any single changed byte in a pinned file, in the model, or in the pins of one block report gives `pin_mismatch` (exit 2); a wrong interpreter gives `interpreter_mismatch`; constants unequal across blocks or ACCEPT_MARGIN not 5.0 give `constants_mismatch` | exit 2 and `role1_refusal.json` |
| TS14 | Session manifest and per-block validity: a block directory not in the manifest (`block_not_in_manifest`); a block manifest or report that does not hash (`manifest_mismatch`); valid false or partial true in any block refuses the whole frequency with every block listed; an absent frequency in one block is not a refusal | the reasons; FB2 with the block table |
| TS15 | Pooling across blocks: counters not unique and ascending across the blocks give `counter_overlap`; D seeds and cluster ids pooled in session order; T10 per night | counts |
| TS16 | Units padding rule: a counter with units rows and no keys row gets accepted false and no table entry; an accepted group missing a phase gives `units_incomplete` | counters listed |
| TS17 | Interface (DRY-1, 6.11): dtypes and casts of ANALYSIS-SPEC 6.2 round trip; margin test on the float32 value (the float32 just below 5.0, 4.9999995, is M8LO; 5.0 is M8HI); units sidecar hash check | `interface_dryrun.json` |
| TS18 | Tier C (D): one decoder call per group; flag rule; withdrawal edge: n = 99 gives "P1 not tested", n = 100 with k = 2 no withdrawal and k = 3 withdrawal (50 k > n) | `tierc_summary.json`, `tierc_<set>.csv` |
| TS19 | Role-0 gate 4.5 (D): one decoder call per group with `ks[0..10]`; zero flagged frames on the three development sets; a flagged frame is printed as `codec_audit_mismatch`; the visibility table of 7.5 | `role0_gate.json` |
| TS20 | Sentences: the templates of 6.5 and 6.6 filled from `role1_truth_<kHz>.json` only; as_built and gated RFS; SENS and SENS_withdrawn; P1S with and without the not-tested clause; forbidden words of W2 absent; W9 phrases absent | fixture `sentences_dev.json` |
| TS21 | RR: RR0, RR1 (F = 1; H_g just above 0.02; FB4; reason order F_ge_1, Hg_above_2pct, FB4) and RR2 (H_g exactly 0.02 unrounded gives RR2) | the three development rows give RR2, RR2, RR1 |
| TS22 | Shuffled-key unit test (4.2): no V and no D among the swapped groups | `shuffle_test.json` |
| TS23 | Determinism: two runs (and --jobs 1 and 2) give identical sha256 of every output except `runtime.json`; ASCII only; sorted keys; no timestamp | identical hashes |
| TS24 | Entry point (3.13): exit codes 0, 2 and 3; a refused frequency writes its file with `measured: false`; `--rf-gate gated` without a conformance row is refused; `--selftest` writes nothing under results/ | as 3.13 |

### 6.11 Dry run through the real npz interface

DRY-1 (run in this revision, fixture based). Because no replay output tree exists yet (ANALYSIS-SPEC 6.2 specifies the files, no
code has written them), the dry run builds, in a temporary directory, a block output for frequency 6140 in the file formats and
dtypes that ANALYSIS-SPEC 6.2 says the driver writes: `keys_6140.npz` (counters uint32, ks uint8, accepted bool, margin5 and margin8
float32, choice int16, t_complete_ns int64, prev_used bool), `units_6140.npz` (counters int64, phases uint8, du uint8 of shape
(M, 716), held and in_time bool), `units_6140.json` and `report.json`, from the fixtures `inputs_dec4merged.csv` and
`modes_dec4merged.csv` (506 accepted groups, 1518 units; synthetic fields: margin5 = max(margin8, 5.0), every group accepted,
t_complete_ns = T(c) + 3.7 s, prev_used false, empty pins). It then reads them back with the reader of 3.1 (casts, padding rule,
sha256 checks, accepted AND choice 0) and runs the audit and T3. Result (fixture `interface_dryrun.json`): the dtypes are as
listed; 506 rows; the M8HI row equals the Dec-4 merged row of 7.1 (495 accepted, V 290, D 108, Uc 3, N 94, n_crc 293, N_c 78, x_c 2,
H_g 2.63 %, H_c 7.86 %, coverage 59.20 %); 0 status or cluster differences against `status_dec4merged.csv` in 506 groups; T3 counts
7263 M8HI and 161 M8LO role-1 ACELP words from the mode bytes in `du`. What it does not show: that the real driver writes these
dtypes (they are those the ANALYSIS spec says it writes), and no refusal path was run.

DRY-2 (stage-2 acceptance test, not run: it needs the stage-2 replay). The ANALYSIS driver end-to-end Dec-4 dry run (ANALYSIS-SPEC
T12, 6.9) writes the output tree of the merged Dec-4 pair; `role1_audit.py` is run on it with a one-block session manifest and
`--rf-gate as_built`. Expected: the Dec-4 merged rows of 7.1, 7.3 (the planted control) and 7.5, and `status_dec4merged.csv` exactly,
because the replay keys of the ANALYSIS writer equal those of the prototype in all 552 groups (7.0). A difference is a stage-2
defect until shown otherwise; it is not tuned away.

## 7. FEASIBILITY (development data, not results)

### 7.0 Fixtures

Index of `examples/dec05/m1-capture/results/spec-evidence/role1/` (all ASCII; sha256 and software versions in
`MANIFEST.json`; the prototype that produced them lives in session scratch and is not committed, but the MANIFEST lists the sha256
of its files, so the fixtures are the reference). Every fixture is regenerated by running code; none is typed.

| File | Content | Regenerated from |
|---|---|---|
| inputs_<set>.csv | counter, margin8, choice, ks_hex, tail0_hex, tail1_hex, tail2_hex: accepted groups only, cipher tails `du[p][698:714]` (dev0448 1183 rows, dev1246 622, dec4merged 506) | the regression input: stage 2 regenerates 7.1 from these files and `modes_<set>.csv` alone |
| modes_<set>.csv | counter, modes_hex: the 60 mode bytes of the group (MODE_POSITIONS of the three data units), accepted groups only | same; the word counts of `status_<set>.csv` and T3 come from here |
| status_<set>.csv | counter, stratum (M8HI, M8LO, I), margin8, status, cluster, repair_col, repair_bytes, repair_gain, crc_valid_repairs, r1_acelp_words, r1_tcx20_words, r1_hq_words, r2_acelp_words, r3_acelp_words, r0_tcx20_words, r0_hq_words, other_e8_f7_words, span12_15 | the audit on inputs_<set>.csv and modes_<set>.csv; compared exactly (repair_gain after formatting with %.3f) |
| regression.json | per set and stratum counts, bounds, records, grammar, invariance, saturation, exposure, words by stratum, span12_15, M8LO groups, failing records; rule variants new, masked_dfirst, stage1 | the audit on inputs_<set>.csv |
| control.json | planted control per set (4.1) | the audit on inputs_<set>.csv |
| derived.json, zero_failure.json, dictionary_false_confirm.json | numbers quoted here that are functions of the other fixtures and of the dev sets (tiers, tier edge cases, RR rows, exposure, gate visibility) | the other fixtures |
| loss_sim.json | loss simulation (6.8) with the group-level tier per trial | `work/devsets` (gitignored) |
| tierc_summary.json, tierc_power.json, tierc_<set>.csv | codec gate (4.3), per-group seeded power | `work/devsets` (gitignored), merged Dec-4 transport, traced decoder |
| role0_gate.json | role-0 transform codec gate (4.5): summary and power | same |
| shuffle_test.json, plaus_sensitivity.json, sametext_spread.json | 4.2, 3.7 and 3.3 numbers | the audit on inputs_<set>.csv (and `work/devsets` for the full units where needed) |
| interface_dryrun.json | DRY-1 (6.11) | the fixtures `inputs_dec4merged.csv`, `modes_dec4merged.csv` |
| sentences_dev.json | the sentences of 6.5 and 6.6 rendered for the three development rows (TS20) | `derived.json` and the templates of this spec |
| causal_vs_batch.json | 1.4 | the replay keys and `work/reflabel/keyed/*/keys.npz` (gitignored) |
| runtime.json | 6.8 | timing run |

DEV runs use the stored file-exact keys of `work/devsets/dev0448.npz` (1183 of 1319 groups accepted) and
`dev1246.npz` (622 of 679); the v1 model was trained on DEV text: in-sample, optimistic. The merged Dec-4 run uses the
ANALYSIS-SPEC 3.4-3.6 replay keys (506 of 552 merged complete groups accepted; out of sample). The Dec-4 replay keys
equal those of the ANALYSIS-SPEC writer's replay in all 552 groups (accepted set, ks of accepted groups, margin8, choice). The
dev rows carry no choice field (read as choice 0).

### 7.1 Regression table the stage-2 implementation must reproduce (M8HI, section 3 rules)

Counts:

| Set | accepted | V | D | W | U | Uc | NF | N | audited | n_crc | audit coverage % | F | F_cons | F_nospan |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dev0448 | 1163 | 978 | 33 | 0 | 0 | 5 | 0 | 147 | 1016 | 983 | 84.53 | 0 | 5 | 0 |
| dev1246 | 610 | 553 | 23 | 0 | 0 | 1 | 0 | 33 | 577 | 554 | 90.82 | 0 | 1 | 0 |
| Dec-4 merged (jl1edu 220059 + edo 220757, replay keys) | 495 | 290 | 108 | 0 | 0 | 3 | 0 | 94 | 401 | 293 | 59.20 | 0 | 3 | 0 |

Bounds and tiers (rounded UP, D11; fixtures `regression.json`, `derived.json`):

| Set | H_g headline % | A_g % | P_g % | D share % | Uc share % | N_c | groups per text | H_c / A_c / P_c % (sensitivity) | tier (6.4) |
|---|---|---|---|---|---|---|---|---|---|
| dev0448 | 1.07 | 0.31 | 1.04 | 3.25 | 0.50 | 105 | 9.37 | 4.44 / 2.82 / 4.44 | bounded |
| dev1246 | 0.86 | 0.55 | 0.82 | 3.99 | 0.18 | 92 | 6.03 | 5.06 / 3.21 / 5.06 | bounded |
| Dec-4 merged | 2.63 | 1.03 | 1.93 | 26.94 | 0.75 | 78 | 3.76 | 7.86 / 3.82 / 7.86 | partial |

x_c = 1, 1, 2 failing clusters; x_c_adj = 0, 0, 0; N_c_adj = 105, 92, 77. Dictionary-extended coverage (audited / accepted):
87.37 %, 94.60 %, 81.02 %. S-bound (d_lo): 1.01 % (89.88 %), 0.89 % (87.59 %), 2.37 % (65.96 %). F_nospan is 0 and no V group lacks a
block fully inside a record on the three rows (so audited, 3.4, equals the set the CRC span covers). These bounds are
feasibility figures on development data, with groups of one text counted as separate trials (5.1).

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

60 planted per set, seed 20261205, spacing > 4 counters, M8HI groups (accepted AND choice 0, not idle; fixture `control.json`):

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
  ciphertext repeat) but clusters have more than one key; the same text with different keys gives nearly the same solver
  outcome (same repair; the M8 differs by more than 1e-3 in 34 of 134 same-text families on dev0448 and 2 of 11 on Dec-4
  merged, `sametext_spread.json`), so clusters, not groups, are the independent units of the sensitivity line. Record start
  phase (stream index mod 3 of the crc_ok records of one cluster): more than one phase for 0 of 108 clusters (dev0448), 86 of
  92 (dev1246), 33 of 78 (Dec-4 merged). The stage-1 review's count of 102 of 105 texts under several alignments used
  per-group offsets inside a record and is not this measure.
* Grammar and invariance: see 3.10 and 3.11. b0 of the crc_ok records is 0x05 or 0x85 for 381 of 423 records on dev0448
  (199 and 182), the rest 0x20-0x25 and 0xa0-0xa5.
* Dictionary false-confirm (A2): top-10 LM runner-up (stable argsort of the score, ties broken by index) single-column wrong
  keys in columns 6 and 7 for CRC-verified M8HI groups matched a seed at another stream index in 24 of 19,560 keys on dev0448
  (24 of 1956 group-column pairs, 1.23 %), 6 of 11,060 on dev1246 (6 of 1106 pairs, 0.55 %), 1 of 5,800 on Dec-4 merged (1 of 580
  pairs, 0.18 %). Revision 1 gave 7 of 1106 pairs (0.64 %) on dev1246 with an unstable sort; the fixed recipe gives 6.
* Codec gate (4.3; `tierc_summary.json`, `tierc_power.json`): three sets pooled, M8HI V groups with at least 3 role-1
  words of the family, random wrong values (per-group seeded, three draws per group). ACELP, 759 groups: right key 3
  flagged (0.40 %); wrong `ks[13]` 32.20 %, wrong column 6 30.70 %; wrong `ks[11]` 0.80 %, `ks[12]` 0.66 %, `ks[14]`
  0.75 %, `ks[15]` 1.10 %, column 7 1.06 % (not distinguishable from right). TCX20, 825 groups: right 0 flagged; wrong
  `ks[14]` 94.87 %, `ks[11]` 73.78 %, `ks[13]` 68.61 %, `ks[12]` 23.92 %, `ks[15]` 12.49 %. Wrong-key groups found by
  the CRC audit (the W groups, all M8LO): 4 of 7 (group, family) tests flagged (TCX20 3 of 3 on dev0448; ACELP 1 of 1 on
  dev1246, 0 of 3 elsewhere). HQ was not re-measured (stage 1: blind to `ks[14]`, `ks[15]`).
* Role-1 ACELP exposure (T3; role-1 words with mode byte 0x50-0x9f counted from `du`, M8HI groups, by status):
  dev0448 2989 words, 80.67 % in V, 87.69 % in V or D; dev1246 4320 words, 88.59 % and 93.85 %; Dec-4 merged 7263
  words, 58.40 % and 80.47 %. M8LO groups contribute 63 (2.07 % of all role-1 ACELP words), 117 (2.64 %) and 161
  (2.17 %) words, of which 18, 15 and 30 sit in M8LO W groups; they also hold 62 and 64, 117 and 116, 160 and 160 role-2 and
  role-3 ACELP words (the upper bound of the solved slots that rule RF conceals). A live CRC gate on role-1 fill would have
  dropped 12.32, 6.16 and 19.54 percent of the M8HI words (V and D kept) or 19.34, 11.42 and 41.61 percent (V only), and removed
  0 observed adjudicated M8HI failures (not recommended, R8).
* Loss simulation: 6.8.

### 7.5 Further checks of revision 2

* Role-0 transform codec gate (4.5; `role0_gate.json`). Over the three sets, accepted groups holding at least one TCX20 or HQ
  role-0 word: M8HI 1403 groups tested (dev0448 1001, dev1246 379, Dec-4 merged 23) and 865 with none, M8LO 23 tested and 20 with
  none. Role-0 words decoded: M8HI TCX20 10,727, HQ 8,681 (and ACELP 1,633, other 2, other_e8_f7 2 in the same groups); M8LO
  TCX20 197, HQ 107, ACELP 41. Flagged frames: 0 in every row, as expected for keys that passed the same decoder call at
  acceptance. Visibility of a wrong byte of `ks[0..10]` (M8HI V groups with a transform role-0 word, 1218 groups, one wrong byte
  per draw, per-group seeded): flagged on a TCX20 or HQ role-0 frame at byte 0 85.31 %, byte 1 30.79 %, byte 2 54.27 %, byte 3
  67.16 %, byte 4 8.87 %, byte 8 0.42 %, byte 10 1.65 %, and never at bytes 5, 6, 7 and 9; ACELP role-0 words in the same groups
  flagged bytes 6 and 7 in 3 and 1 groups and bytes 5 and 9 in none. So a clean 4.5 result says something about `ks[0..4]` and
  almost nothing about `ks[5..10]`; the CRC witness (V groups certify all 16 bytes, `ks[0..10]` included, R11) is the only
  check of those.
* PLAUS sensitivity (3.7; `plaus_sensitivity.json`): the M8HI F_cons is the same at -2, -10, -20, -25 and -30 on all three rows
  (5, 1 and 3); the M8HI F (adjudicated) is 0 at -10 and -20 on all rows and moves only at -2 (Dec-4 merged 3) and at -25 and -30.
* Same-text M8 spread (3.3; `sametext_spread.json`): 34 of 134 families (dev0448), 0 of 0 (dev1246: no family with two groups
  fully inside the same record offset), 2 of 11 (Dec-4 merged) have an M8 spread above 1e-3; the largest spreads are 6.79 and
  4.24.
* Rescue (1.2): 0 accepted groups with choice > 0 and 0 rescues on Dec-4 merged (`interface_dryrun.json`, `regression.json` key
  `choice_gt0_accepted`).
* DRY-1 (6.11): fixture-based dry run through the npz interface, 0 status differences in 506 groups. DRY-2 is not run.
* Run in this revision by the prototype, not as the stage-2 test code: the regression (TS10, including the byte-identical
  regeneration of `status_<set>.csv`, all columns, from `inputs_<set>.csv` and `modes_<set>.csv` alone), the planted control, the
  shuffle, the PLAUS sweep, the same-text spread, the role-0 gate, the loss simulation, the dictionary check, the rendering of the
  sentences of 6.5 from the templates of this spec, and DRY-1. Not run: the idle rule (no idle group on the development rows),
  the tests of 6.10 as code, any refusal path, the mixed-receiver count, and DRY-2.

## 8. Fixed parameters

| Name | Value |
|---|---|
| M8_MIN (M8HI / M8LO split) | 5.0 (the existing `ACCEPT_MARGIN`, read from `scripts/group_text_keys.py` and asserted); tested on the float32 value of margin8 |
| Idle | margin8 == +inf; status I; own row; M8-usable = M8HI + I |
| Audit population | live-accepted (top candidate, choice 0) groups; rows with choice > 0 and margin5 >= 5.0 are rescues, listed, never audited |
| Fill block | 16 x 0xBB |
| Header rule | b0 & 0x58 == 0; L = ((b0 & 7) << 4) \| (b1 & 0x0F); L even in 2..92 |
| Record | nb = ceil((L + 4) / 16) blocks; CRC = crc_hqx(R[:L+2], 0xFFFF) XOR 0xFFFF, big-endian |
| Fully inside | 16 (k + 1) <= L + 4; a group is audited for key bytes 12-15 only if one of its blocks is fully inside a parsed record |
| Cluster id | SHA-256 of bytes([R[0] & 0x7F]) + R[1:12]; invariance gate 10 x ids <= 11 x texts, texts = SHA-256 of R[2:L+2]; a failed gate withdraws the cluster line only |
| Grammar gate | crc_ok >= 30 and 10 x crc_ok >= 9 x parsed, parsed = crc_ok + crc_fail |
| Precedence | I, V, W, Uc, U, NF, D, N |
| Seed block | fully inside a crc_ok record, >= 8 distinct byte values, not fill; tie: lowest stream index |
| Near-fill | 12 <= number of 0xBB bytes in a 16-byte block <= 15 |
| Repair search | single column, 8 columns x 65535 values; L and nb held fixed; PLAUS = -10.0 nats; W iff exactly one plausible CRC-valid repair |
| Model | `models/kcbs-text-keys-v1.npz`, sha256 a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321 |
| Headline bound | exact one-sided 95 %, `scipy.stats.beta.ppf(0.95, x+1, n-x)`; H_g = u(F_cons, n_crc) at GROUP level on the CRC population V + F_cons; sensitivity H_c = u(x_c, N_c) |
| Rounding | printed percentages UP to two decimals, ceil(v x 10000 - 1e-9) / 100; tests unrounded |
| Tier thresholds | group counts n_crc 299 and 59; audit coverage 0.80 (5 n_crc >= 4 accepted); n_crc < 59 or accepted = 0 gives not measured |
| Unit | per capture and frequency; all blocks of the session manifest in one call, all nights |
| Time blocks | 30 minutes, anchored at the capture start (earliest manifest block of the frequency), UTC, group time T(c) of 3.1 |
| Planted control | seed 20261205; 60 planted; spacing > 4; minimum 30; accepted AND choice 0, M8HI non-idle only |
| Codec gate (role-1, 4.3) | ACELP >= 2 flags, TCX20 >= 1 flag, tested = >= 3 words of the family, HQ unused; spacer 4 erased slots; one decoder call per group; withdrawal when n >= 100 and 50 k > n per family; n < 100 prints "P1 not tested" |
| Role-0 gate (4.5) | groups with >= 1 TCX20 or HQ role-0 word; `ks[0..10]`; one decoder call per group; report only; nonzero flag is the anomaly codec_audit_mismatch |
| RR | F >= 1 or H_g > 2.00 % (0.02) or FB4 switches role-1 fill off in the sentence; report sentence only; thresholds fixed until a numbered amendment |
| Shuffled-key test seed | 20261205 |
| Pins and interpreter | the hard-pin table of ANALYSIS-SPEC 6.5 (copy in 3.12); `work/venv311/bin/python`, Python 3.11, numpy 1.26.4, scipy 1.13.1 |
| Runtime budget | 2 minutes per frequency per 10,000 accepted groups with at most 100 localisation pairs, plus 0.45 s per further pair (monitoring only) |

## 9. Open questions (owner, and Mythos where marked)

Each question is answered by the revision where marked; the open ones are pending decisions in section 11 with the
recommendation applied in the text.

* Q1 Headline unit. Applied: GROUP level, H_g = u(F_cons, n_crc), with the cluster level as a sensitivity line and the
  correlation caveat beside every bound (5.1, 6.5; Mythos reply Q2). Cost of group level: it counts 3.76 to 9.37 groups of one
  text as separate trials, so it is the optimistic reading if failures follow the text (dev rows: H_g 0.86 to 2.63 % against H_c
  4.44 to 7.86 %). Cost of cluster level (revision 1): its bounded tier needs 299 distinct texts, unreachable on a carousel of 78
  to 105 texts, so the best wording could only be "partial". Recommendation: group-level headline, group-level tiers
  (299 and 59 as group counts, coverage 0.80), cluster sensitivity printed [PENDING DECISION R1: owner]. Whether a longer capture
  brings new texts is unmeasured; T10 measures it.
* Q2 Ceiling for default-on role-1 fill. Applied: the pre-committed rule RR (6.9) instead of "none" [PENDING DECISION R3: owner];
  it is a report sentence only (contract C-8) [PENDING DECISION X4: owner]. A ceiling at zero failures needs 149 groups for 2 %
  and 299 for 1 % at group level, which the lossless development rows reach (983 and 554 groups) and the Dec-4 merged pair
  (293) does not.
* Q3 M8 >= 5.0 versus lower. Keep 5.0 [PENDING DECISION R7: owner] (the same question as ANALYSIS-SPEC A6). Cost: 1.70 % (dev0448),
  1.93 % (dev1246), 2.18 % (Dec-4 merged) of accepted groups are M8LO and lose role-1 use under rule RF. At M8 < 5 the audit finds
  8 wrong of 34 audited and right keys exist at 2.5-5 (16 right, 0 wrong, too few to bound). Lowering to 2.5 would need 299
  groups in that band to bound.
* Q4 (Mythos) Is a single CRC-16 trial per record acceptable given the earlier caution about CRC-16 confirming keys under
  many trials? The audit measures one decision, no search; worst case 2^-15 per record per wrong group, planted control
  0 of 180 passes, dictionary mechanism 0.18 to 1.23 % conditional on a wrong key, and the pre-fixed grammar gate (3.10)
  now stops a collapsing record grammar from being read either way [PENDING DECISION R6: Mythos]. Cost of refusing: none
  for role-1 use (nothing else gives a bound); the report would be descriptive only.
* Q5 (owner and Mythos) Role-0 escape and the transfer of the sealed-TEST bound. Stage 1 reported group 44406886 (Dec-4 edo
  220757 and the merged pair) as a probable role-0 key error (NF, wrong `ks[0..1]`). It is the history artefact of the batch audit
  that ANALYSIS-SPEC 3.6 replaces: under the isolated per-candidate audit the replay keeps another candidate for that group, its
  key is the one in which the group is status D (margin8 16.33, choice 0), its phase-1 block is exactly fill and its phase-2
  block starts with a valid header (bytes 0x05 0x4c, L = 92; 1.4, `causal_vs_batch.json`, `status_dec4merged.csv`). So the stage-1
  reading (an out-of-sample escape against the 0 in 1,782 of protocol section 7) is withdrawn. This is also the group behind the
  one wrong reference label of 5 December (`examples/dec05/reflabel/README.md` and `KEY-44406886.md`: the batch key was the
  solver's second candidate): that the label was right and the batch key wrong is probable and not CRC-proven (the group is D
  under the replay key, NF under the batch key, V under neither), and the published 885 of 886 stays until rescored by whoever
  holds the sealed data. The open question, answered by the wording of 1.4 (contract C-10), is whether the protocol section 7
  figure (0 errors in 1,782 labelled on sealed TEST, bound about 0.17 %, "history-free") transfers to the isolated live gate:
  it does not, it is quoted only as measured with the batch harness (shared decoder state, alternative-candidate fallback,
  neighbour pass; the 1,782 are not stratified by family, and the text model was trained on general Korean text plus the two DEV
  captures) [PENDING DECISION A5: both] (merged with ANALYSIS-SPEC A5, which was R4 of revision 1). A related free by-product: a
  CRC-valid record certifies all 16 key bytes including `ks[0..10]`, so the V count is also a count of role-0 keys with a CRC
  witness [PENDING DECISION R11: owner].
* Q6 Live CRC gating of role-1 fill inside the replay. Not recommended [PENDING DECISION R8: owner]: it would drop
  6.16 to 19.54 percent of the M8HI role-1 ACELP words if V and D groups are kept, 11.42 to 41.61 percent if only V
  groups are kept (7.4), it needs later data units that the causal path does not have, and it would have removed 0
  observed adjudicated M8HI failures. Cost of declining: none.
* Q7 Optional reflabel run (Tier D) if streams are up. Recommendation: no new work; weakest source and covers
  `ks[11], ks[12]` only [PENDING DECISION R9: owner].
* Q8 Grammar drift on a new capture. Answered by 3.10: a changed record grammar that makes crc_ok fall below 90 percent
  of parsed records, or below 30 records, gives grammar-unverified and no failure count; the numbers are in R10.
* Q9 Mythos extras, answered in the text: the margin field is the solver's `margin` as saved (margin8, 1.2) and not a recomputation;
  a mixed-receiver group is complete if all three phases are held and the audit decodes the merged units (1.2, T9 counts them);
  idle-message keys are accepted without a margin and form their own row I (3.9); the alternative fallback and the neighbour pass
  are not part of the live rule (1.2, 1.4); "audited" requires that the CRC span include key bytes 12-15 (3.4).

## 10. Hygiene and non-claims

* Unverified: premise P1 (text-key bytes `ks[11..15]` mask role-1 j0..j4) on the registered capture (evidence on
  development data only: codec-gate rates, Tier D for `ks[11], ks[12]`; 4.3 fixes the withdrawal threshold in advance);
  the header grammar (inferred from data, consistent with the solver's header prior) on the registered capture;
  independence of clusters and the function-of-text assumption (the same text appears under several stream phases on
  dev1246 and Dec-4, and the M8 of one text differs between groups by more than 1e-3 in 34 of 134 families on dev0448); the
  registered capture's coverage, loss pattern and number of distinct texts; DEV is in-sample for the v1 model; TCX and HQ
  gate power was measured on the development sets only (HQ not re-measured in this revision); the role-0 gate (4.5) sees
  `ks[0..4]` well and `ks[5..10]` hardly at all (7.5); per-byte codec harm is taken from the A1 document; the idle rule (3.9),
  the mixed-receiver count and every refusal path were not run on data in this revision; the tests of 6.10 are specified, not run;
  DRY-2 (6.11) is not run and DRY-1 is fixture based; the stage-1 per-recording Dec-4 rows were dropped, not re-run; the claim
  that the sealed-TEST bound of protocol section 7 transfers to the isolated audit (it does not, A5); the claim that the label of
  44406886 was right (probable, not CRC-proven).
* The audit certifies the 16-byte key of audited groups, and only V groups carry a CRC witness. It says nothing about
  `ks[16..42]`, the copied j5..j10, the audio, or the unaudited N groups, which are exactly the groups a wrong key can
  hide in (a wrong key in a fill or header block can stop a record from parsing); coverage and the S-bound are printed
  for that reason. Audited groups are a selected subset (those whose records parse); the bound does not extend to the others.
* The group-level bound counts the groups of one text as separate trials (5.1); the correlation caveat is printed beside it and
  the cluster line is the other reading. Neither is a bound on the live gate's error rate (A5).
* No raw audio, no change to listener v3, `scripts/group_text_keys.py` or `models/`; stage 2 adds files under
  `examples/dec05/m1-capture/` only (the audit, its tests, and `receiver_m8.py`).
* Sealed data: the audit, its tests and its fixtures never open anything under `contrib/kcbsdrm/reference` or
  `contrib/kcbsdrm/keys` and never recurse over the repository root or `contrib/`; the sealed-TEST figures quoted in 1.4 and
  Q5 are quoted from protocol section 7 and from the Mythos reply, not re-measured here.

## 11. Pending decisions

Every row is applied in the text with the recommended option and marked [PENDING DECISION <id>: who] at its first point of use
(contract C-13); this table is the only list. "Who" is the person whose answer is needed: owner, Mythos, or both. Mythos
answers are folded in by the orchestrator. R1 to R11 are the decisions of this spec (R4 of revision 1 is merged into A5; R7 is the
same question as ANALYSIS-SPEC A6); A2, A4, A5, A14, X1, X3 and X4 are the cross-spec ids, with the same question as in
ANALYSIS-SPEC section 8.5 where that spec holds the row. A frozen spec has this table empty.

| Id | Who | Question | Recommendation (applied) | Cost of each option | Depends on |
|---|---|---|---|---|---|
| R1 | owner | Headline unit and tier thresholds: group-level headline and tiers (299 and 59 as group counts, audit coverage 0.80) with the cluster level as sensitivity line, keep the cluster-level headline and tiers of revision 1, or lower the cluster bounded threshold | Group level, with the cluster line and the correlation caveat CAV beside every bound. It is the numbered amendment of 5.1: committed with the freeze, before any registered block is analysed, stating that the cluster-level bounded tier was unreachable and that the reviewer found it. T10 measures whether other nights carry other texts | Option table below | A2 |
| R2 | Mythos | May the dictionary confirm D enter the headline, or only the CRC-only count V + F_cons | No: D stays supplementary with its share beside every bound | With D the Dec-4 merged group bound falls from 2.63 % to 1.93 % while D is 26.94 % of audited groups with a false-confirm mechanism of 0.18 to 1.23 % conditional on a wrong key; dev0448 and dev1246 change by 0.03 and 0.04 points (1.07 to 1.04, 0.86 to 0.82) | none |
| R3 | owner | Decision rule for default-on role-1 fill: no rule, RR on the conservative group bound, RR on the adjudicated bound, or a positive acceptance at 1 % | RR as written in 6.9 (F >= 1 or H_g > 2.00 percent switches role-1 fill off in the sentence; the audit can only switch off) | (a) No rule (stage 1): the read-out stays post hoc. (b) RR on H_g <= 2.00 %: dev rows RR2, RR2, RR1 (Dec-4 merged 2.63 %: three Uc groups beside two M8LO W groups). (c) RR on A_g <= 2.00 %: all three RR2 (0.31, 0.55, 1.03 %) but relies on the language model for Uc. (d) Positive acceptance H_g <= 1.00 %: needs 299 groups at zero failures; dev1246 only (0.86 %), dev0448 1.07 % fails | R1, X4 |
| A5 | both | Does the 0.17 percent sealed-TEST bound of protocol section 7 (0 errors in 1,782 labelled, "history-free") transfer to the live gate (rule LA, isolated per-candidate audit)? Merged with R4 of revision 1 and with ANALYSIS-SPEC A5 | Do not transfer: quote it only as measured with the batch harness (wording of 1.4, contract C-10), with no bound claimed for the live gate until a registered capture measures one | Re-run cost: one pass of the sealed TEST labels through the isolated audit (not done here; sealed data are not touched by this spec). Without it the Dec-4 evidence is one group (44406886) whose status depends on the harness | A14 |
| R5 | owner | Is rule RF (role-1 fill and role-2 and role-3 solved slots used only in M8-usable groups: accepted with margin8 >= 5.0, or idle) a conformance requirement of M1, and who builds the wrapper receiver_m8.py (no pinned file edited) | Yes: protocol section 7 already requires it, so conformance is not an amendment. Owner of the change: the orchestrator (stage 2). Until done the report prints the as_built sentence | Doing it: M8LO groups (1.70 to 2.18 percent of accepted groups on the development rows) lose role-1 fill and their solved slots. Not doing it: role-1 words from M8LO groups (2.07 to 2.64 percent of ACELP role-1 words) stay outside every bound and 8 of 34 audited M8LO keys are wrong | X3 |
| R6 | Mythos | Is a single CRC-16 trial per record acceptable evidence (no key search, worst case 2^-15 per record per wrong group) | Yes, with the grammar gate 3.10 and the planted control as written | Refusing: the report is descriptive only; nothing else gives a bound | none |
| R7 | owner | Keep M8_MIN = 5.0 or lower it (the same question as ANALYSIS-SPEC A6) | Keep 5.0 | Lowering to 2.5 returns 16 audited right keys and 0 wrong in 2.5-5 but needs 299 groups in that band to bound; M8LO is 1.70 to 2.18 percent of accepted groups | none |
| R8 | owner | Live CRC gating of role-1 fill inside the replay | No | Gating drops 6.16 to 19.54 percent (V and D kept) or 11.42 to 41.61 percent (V only) of M8HI role-1 words, needs later units, removed 0 observed adjudicated failures | none |
| R9 | owner | Run the optional Tier D reference labels | No new work | Weakest source: covers `ks[11], ks[12]` only, 2.6 percent failure rate on Dec-4 labels | none |
| R10 | owner | The pre-fixed gate numbers: grammar gate (90 percent of parsed, at least 30 crc_ok), cluster-invariance gate (ratio at most 1.10, withdraws the cluster line only), PLAUS = -10, Tier C withdrawal (above 2.0 percent among V groups, n >= 100) | Keep as written | Development values: crc_ok share 98.42 to 99.59 % (124 to 423 records), ids/texts 1.01, 1.00, 1.00, Tier C false alarm 0.40 % pooled (1.12 % on dev0448 alone). Tighter limits risk withdrawing on noise at small n (false-withdrawal probability 0.78 % at n = 100 for a true 0.4 %); looser limits risk reading a collapse as keys | none |
| R11 | owner | May the V count be reported as a count of CRC-witnessed role-0 keys too (a CRC-valid record certifies `ks[0..10]`) | Report the count in T9, no change of protocol claim | None beyond reading the line | none |
| A2 | owner | Which blocks enter the M1 aggregate, and the definition of a session (3.1; ANALYSIS-SPEC 4.9): the session manifest lists every committed block manifest, all blocks in one audit call per frequency | As 3.1: no block can be left out after its numbers are seen; a valid-false or partial block refuses the whole frequency (FB2) and every block is listed | Other definitions (one block per audit; a night as evening to morning) change the nights count and which blocks pool; dropping a block or a not-measured block after seeing numbers would be a post-data selection | ANALYSIS-SPEC A2 |
| A4 | Mythos | Honest wording of the music rows: the music subset is conditional on windows recognisable as music (T8) | The caption "conditional on being recognised as music" with the number of qualified windows beside it; the tier of the subset on its own n_crc and coverage | Any other wording changes no number; a headline without the caveat would overstate music | ANALYSIS-SPEC A4 |
| A14 | owner | Live accept rule: only the TOP candidate may be accepted, after the isolated per-candidate role-0 audit and margin5 >= 5.0 (rule LA), or the batch rule that accepts the first audit-passing candidate whatever its rank | LA; rescues are counted and listed, never accepted, never audited | LA costs 0 of 757 accepts on Dec-4 (ANALYSIS-SPEC 3.6) and keeps the key the margin was measured on; the fallback would accept an alternative whose margin belongs to another key, which no bound covers | A5 |
| X1 | owner | Who owns the protocol section 7 role-0 codec-gate audit | This spec, section 4.5 (report only, no bound); the condition-1 slot count and the role-0-as-hidden truth runner stay outside this spec (stage-2 pieces owned by the orchestrator) | New code and tests (a few seconds per thousand groups per set); without an owner the M1 report lacks a protocol 7 deliverable. The gate sees `ks[0..4]` and hardly `ks[5..10]` (7.5) | ANALYSIS-SPEC X1 |
| X3 | both | Scope of the M8 gate: role-1 fill slots only, or also the role-2 and role-3 solved slots built from them | Gate both (rule RF, 1.5), in receiver_m8.py without editing a pinned file | More slots concealed in M8LO groups (T3 prints the role-2 and role-3 ACELP words as the upper bound); gating role-1 only leaves solved slots that rest on unchecked bytes | R5, ANALYSIS-SPEC X3 |
| X4 | owner | Does the read-out rule RR change the shipped policy or LISTEN arm S | RR is a report sentence only; arm S keeps role-1 fill in M8-usable groups and the session line prints the RR sentence beside it (contract C-8) | The Dec-4 merged row fires RR1 (2.63 percent) while LISTEN measures fill on; the alternative builds arm S with fill off and runs this audit before the kit | R3, ANALYSIS-SPEC X4 |

R1 options on the three development rows (`derived.json`, `r1_options_tier_per_row`; zero-failure floor from section 5):

| Option | Level | Bounded | Partial | Tier of dev0448 / dev1246 / Dec-4 merged | Zero-failure floor | Cost |
|---|---|---|---|---|---|---|
| G group level (recommended, applied) | group | n_crc >= 299 and coverage >= 0.80 | 59 <= n_crc <= 298 | bounded / bounded / partial | 1.00 % at 299 groups | Counts 3.76 to 9.37 groups of one text as separate trials; mitigated by CAV and the cluster line printed beside it |
| K keep cluster level | cluster | N_c >= 299 and coverage >= 0.80 | 59 <= N_c <= 298 | partial / partial / partial | 2.82 % (105 texts), 3.21 % (92), 3.77 % (78) | Bounded is unreachable on a carousel of 78 to 105 texts; the best honest wording is partial |
| L lower the cluster threshold by amendment | cluster | N_c >= 99 and coverage >= 0.80 | 59 <= N_c <= 98 | bounded / partial / partial | 2.99 % at 99 texts | Chosen after seeing 105, 92 and 78 texts, so post hoc; a "bounded" claim of about 3 % that two of three rows still miss |
