# LISTEN-SESSION-SPEC: listening session generator and scorer for the M1 "music covered" capture (pair trials, one informed listener)

Status: SPEC, stage 1e, revision 4 (after the stage-1d re-review, spec-reviews/listen-rereview-stage1d.json, verdict freeze_with_changes, and the stage-1d contract check) after the stage-1c re-review of 2026-12-05 (examples/dec05/m1-capture/spec-reviews/
listen-rereview-stage1c.json, verdict freeze_with_changes, 9 minor changes), the stage-1c contract check (contract-check-stage1c.json, findings
G1 to G19, those that concern this spec), the stage-1d decisions D3-1 to D3-11 of the orchestrator, the interface contract v2 (items C-1 to C-13) and the
Mythos reply on the specs (docs/consult/mythos-specs-reply-2026-12-05.md); revision 2 followed the stage-1b re-review (listen-rereview-stage1b.json, 5 major
and 11 minor changes) and the cross-spec consistency report of that stage, revision 1 the stage-1 review (listen-review-stage1.txt, verdict not_ready,
17 changes). The stage-1e text fixes were checked once by an independent verifier (spec-reviews/verify-stage1e.json), and the pending decisions of Appendix E are open; for
freezing by a commit that precedes the first registered listening kit being built. Nothing in this file has been run on registered
data; there is none yet. This document specifies; it does not implement. Stage 2 implements it as
`examples/dec05/m1-capture/listen_session.py` plus tests; this document is the contract and the implementation may not choose
anything this document fixes. Choices that belong to the owner or to Mythos are applied here with the recommended option, marked
inline at their first use as [PENDING DECISION <id>: owner|Mythos|both], and listed with question, recommendation, cost of each
option and what each depends on in the tables "Pending decisions" (Appendix E, the last section); a frozen spec has those tables
empty. Pending decisions of this spec carry ids with the letter L; the ids with the letters A and X belong to the sibling specs
(ANALYSIS-SPEC.md, ROLE1-TRUTH-SPEC.md) or, for two of them, to this one, and are applied here as written there (second table of
Appendix E). The level rules are written LR0-LR3, the unit tests UT1-UT24, the build checks B1-B18 and the feasibility checks
FC1-FC19, so no id is used twice.

It instantiates `docs/M1-capture-plan-2026-12-05.md` section 8 (listening session) and `docs/M1-protocol-2026-12-05.md`
sections 2, 3 and 6 (never worse than the simple alternatives; gaps measured; blind A/B on >= 20 music excerpts). It
changes no word of either; where this spec reads a protocol sentence literally and the reading costs something, the cost is
said and the choice is a pending decision. The aggregation rule is the one the owner agreed on 2026-12-05 (plan section 8): a
programme fails if the alternative is preferred in more excerpts than the shipped policy is, ties ignored, and every single
preference for an alternative is listed by name.

Interface with the sibling specs (ANALYSIS-SPEC.md, ROLE1-TRUTH-SPEC.md, same directory; interface contract v2). Names fixed by the orchestrator:
statuses S1..S7 are the group statuses of ANALYSIS-SPEC 4.2 (S5 = partial); the margin strata are M8HI (margin over all eight
columns, margin8 >= ACCEPT_MARGIN = 5.0, read from the frozen `scripts/group_text_keys.py`), M8LO (margin8 < 5.0) and idle provenance (margin +inf,
its own row wherever strata are printed, never merged into M8HI or M8LO); M8-usable = M8HI plus idle (ANALYSIS-SPEC 4.2); the
replay outputs read are those of ANALYSIS-SPEC 6.2 (keys_<kHz>.npz, units_<kHz>.npz, groups_<kHz>.csv, labels_<kHz>.json,
report.json) and results/session/session-manifest.json of ANALYSIS-SPEC 4.9. The keys file carries choice in {0, -1}, alt_choice and rescue (ANALYSIS-SPEC 3.6, 6.2);
the column mixed_rx of groups_<kHz>.csv is required (ANALYSIS-SPEC 3.3, 6.2). A frequency-block whose report.json entry has valid=false or partial=true
contributes nothing and is listed NOT MEASURED with block id and reasons; the other blocks of the same frequency are summed and the
frequency line states n of m blocks measured; other frequencies are unaffected; every committed block is listed either way (no omission
after the numbers are seen) [PENDING DECISION A2: owner]. ROLE1-TRUTH-SPEC 3.1 and LISTEN-SESSION-SPEC 2.2 refuse such a frequency-block
(reasons valid_false, partial) and continue with the other blocks and frequencies. Consumers cast counters to int64 and margins to
float64 and test margin >= 5.0 on the float32 value (ANALYSIS-SPEC 6.2, 2.4 here). "Capture session" and "night" are used as in ANALYSIS-SPEC 4.9 (one UTC date of block start); "listening session" is this
spec's object (2.3). The two manifests are different files and the full name is written at every use: session-manifest.json is the capture session's (ANALYSIS-SPEC 4.9), listen-manifest.json is
the listening session's (2.3), a subset of it.

Labelling. Every number in sections 13 and 15 marked FEASIBILITY CHECK ON DEVELOPMENT DATA comes from runs on development
data (March/November group sets, the development streams of docs/CREDITS.md provenance, the Dec-4 merged pair). They show
that the method runs and what to expect. They are not results and may not be cited as evidence about the registered capture.
No registered data was read. No listening was done. The numbers were regenerated by running code at HEAD 461bb952 with the
shipped v3 gate restored; the numbers that stage 1d changed or added (the session-level lines of FC8, FC11 with its session-line column, the span label of FC16, and the new
FC19: informative conceal-only excerpts, the N3 sample, the key fields and the mixed-receiver count of the Dec-4 pair, the follow-up panel) come from the scripts named in `sources.json`;
the others are the stage-1c and stage-1b fixtures, whose inputs did not change (no pinned file differs between fa025fda and 461bb952, 3.1). The committed tables are the small fixtures in
`examples/dec05/m1-capture/results/spec-evidence/listen/` (called "the fixtures" below; index and generating method in
`index.json`, a sha256 for every file in `MANIFEST.json`, scripts in `sources.json`, list in section 15). This spec cites the
fixtures, not any session scratch file.

Pins at revision: HEAD 461bb952; all pinned hashes of section 3 were recomputed there by one script (none of the 43 pins of stage 1c changed;
8 files and 2 package versions had been added at stage 1c, 3.5).

## 0. What this session decides and what it does not

The session answers one question per programme: does a listener, hearing two clips of the same 9.6 s of broadcast music
in blind pairs, prefer conceal-only or estimator-alone to what the shipped receiver plays. It is condition 2 of the
protocol (blind A/B on at least 20 music excerpts with a hidden reference and a floor anchor, ties pass), read literally:
fewer than 20 excerpts means condition 2 is NOT_MEASURED (6.5, 11.6) [PENDING DECISION L9: owner], and so does a conceal-only half with fewer than N_C_MIN = 20 informative excerpts (6.8, 11.6) [PENDING DECISION L1: both].

Of protocol condition 3 the session covers ONLY the received-unkeyed part: words that arrived in time but whose group was not
keyed in time (status S2, and the received words of the one S5 group an excerpt may contain), which the live receiver
conceals and which every excerpt concentrates on. It does NOT cover the reception gaps of condition 3: PLC of missing groups
(S6, S7) and the concealment of late groups (S3, S4) never occur in an excerpt (6.2 clause 2: no S3, S4, S6 or S7 group; an S5 group none of
whose held units was admitted in time has no transport counter, is padded with lost frames by the adapter (4.1) and is concealed by the decoder as PLC, and
such padded groups are counted per excerpt, `padded_groups`, 6.7) and are not judged by ear; they
are covered by the coverage numbers of ANALYSIS-SPEC only. Whether condition 3 needs a listening session on missing-group PLC
is a pending decision [PENDING DECISION L10: owner] (recommended: no, the coverage numbers and the stock decoder's PLC are
the evidence; if yes, a second kit type is a new numbered amendment, not part of this spec). The recommended option departs from the frozen sentences that call condition 3 a listening check (protocol 3 heading, plan 1 row 3, plan 8 title) and is request A-8 of the Departures table of ANALYSIS-SPEC 8.5; nothing of S3, S4, S6, S7 audio is heard.

The session is not a quality score of the shipped receiver, not a comparison with the broadcast original (which does not
exist for registered content), and not evidence about any listener but the owner (section 12).

Not in scope and not done here: choosing the capture, the replay itself (ANALYSIS-SPEC), the committer bound, the
role-1 truth audit (ROLE1-TRUTH-SPEC), the gap-only estimator-vs-conceal development listen (GAPONLY, finished: conceal above
estimator in 4 of 4, examples/dec05/music/listen/GAPONLY-RESULTS.md). The plan and protocol deliverables that no spec of this directory owns (the
condition-1 count of slots without a named rule, the role-0-as-hidden truth runner; the role-0 codec-gate audit is ROLE1-TRUTH-SPEC 4.5) are stage-2 pieces
of the orchestrator, and so is the protocol 3 clause "end-to-end within 3 points of the worse of inside-keyed and estimator-alone", a reported metric and not a gate that reads not measured when no
estimator-alone number exists; none of them is done here [PENDING DECISION X1: owner] (ANALYSIS-SPEC 0.6).

0.1 What kind of session this is. One listener, who knows the policy, the arms and the hypotheses: a single informed listener, which is not a blind
test, and no report may call it one; every sentence about the result says "single listener, aware of the hypotheses". What is hidden is the arm of each clip (file
names, positions and order carry none; the key is sealed), not the hypothesis. What makes the session a check on that listener: a trial order generated by
script and sealed, with its hash committed before the first sitting (9.6, B17); the A/B position randomised and balanced inside every stratum (9.4 step 3);
the six designed identical pairs and the null T-C pairs, reported separately (11.2); and the validity trials, which show only that this listener can tell
reference from floor on development material through the same chain. No true audio exists for the registered excerpts, so a preference there is a
preference between arms only, with no absolute anchor (5). A second listener who does not know the arms, even for half the trials, would be reported
separately and never pooled; recruiting one is an owner decision, and nobody is recruited without the owner [PENDING DECISION L4: both] (12).

## 1. Decisions in one table

| # | Decision | Fixed value |
|---|---|---|
| D1 | Arms | S shipped (scheduler.schedule with Config() = gate v3, role-1 gain auto, plus the receiver wrapper of 4.2 [PENDING DECISION L8: both]: rule RF of ANALYSIS-SPEC 3.12 (role-1 fill and the role-2 and role-3 SOLVED slots built on it only in M8-usable groups) [PENDING DECISION X3: both]
and rule LA (a group is accepted only if the top candidate passes the isolated per-candidate audit; `accepted` is the replay's flag and is never recomputed here) [PENDING DECISION A14: owner], solver run by the generator), C conceal-only (S with every FILL and SOLVED slot concealed: role-0 exact words only), E estimator-alone (music estimator on the clear octets of the in-time units, nothing from the keys; the call is written out in 4.2 and 7.1). The estimator is retired as an M1 gap fill, so the gap-only arm G is closed: not built, not selectable. Whether the E half stays, and at what size, is [PENDING DECISION L2: owner]: applied here is the half cut to about 10 trials by rule RE (9.1), which needs the numbered amendment drafted in Appendix F (row A-4 of the Departures table, ANALYSIS-SPEC 8.5). |
| D2 | Trial format | Pair of two clips of the same excerpt, answer first / second / tie / void. 9.6 s clips (8 groups, 307,200 samples at 32 kHz, mono, 16 bit). |
| D3 | Size | N_EX = 20 excerpts required by protocol section 6; 3 to 8 per programme; at most 6 programmes; at least one used programme per label family present (6.5) [PENDING DECISION L6: owner]. 10 <= total < 20: built and scored as SUPPLEMENTARY, CONDITION2_LISTEN reads NOT_MEASURED; total < 10 after the replacements: no session. Every excerpt has one primary trial (T-C, or T-E in a C_NOT_TESTED programme); extra T-E trials (rule RE, 9.1) bring the E half to at least 10 trials where the excerpts allow; trials = N + extras + 20 = 40 to 52 at N = 20, in two sittings of equal size within one trial (20 to 26). |
| D4 | Selection | Frozen rule of section 6 from replay output only (status, keys, units, labels); fill_slots counts FILL slots only; no listening enters it. Two mechanical replacements only (near-silence, rail), applied after rendering a replacement pool (6.6, 6.9). |
| D5 | Render | Per (block, frequency, programme) span, every arm decoded once with full decoder history by the stock TS 26.443 decoder, lost slots as G.192 bad frames; the excerpt is cut from the span decode. The solver of the v3 gate is run by the generator on the used spans only. Cold-start per excerpt is not allowed (7.2, FC12). |
| D6 | Levels | No loudness normalisation anywhere. S, C, REF, S_dev, FLOOR keep the decoder's own level. E is scaled by one gain per excerpt to the active-frame RMS of S (rule LR1, section 8) [PENDING DECISION L12: Mythos]. |
| D7 | Reference | Hidden reference only on a development-truth panel of 10 windows from 4 development streams, enumerated in 5.1 (the registered broadcast has no truth) [PENDING DECISION L3: both]. Floors are frame-loss floors: Q_R = 0.90 on the panel, Q_S = 0.80 on registered S. |
| D8 | Validity trials and gates | VF-S 4, VI 6, VF-R 4, VR 6. Gates G1, G2, G3 and a void limit (11.2). G1 carries the validity (floor rejected in 7 of 8, at least 3 per kind); G2 is a sanity line (REF preferred in at least 4 of 6 and S_dev in at most 1: a coin-flipper passes 0.109); G3 is evaluated on the six designed identical pairs VI only (at most 1 of 6 preferred); null T-C pairs are reported separately. G1 and G3 relax the literal wording of the protocol and plan [PENDING DECISION X5: owner] (11.2). The gate values were set from assumed listener models and may be changed ONCE by a numbered amendment after a pilot sitting on the development panel, committed before listen-manifest.json and before any registered excerpt is rendered (13.3, B16) [PENDING DECISION L5: owner]. A failed gate discards the session, as the protocol says. |
| D9 | Aggregation | Per (programme, alternative), unit = the excerpt [PENDING DECISION X6: owner]: n_ship = excerpts whose trial preferred the shipped policy, n_alt = excerpts whose trial preferred the alternative, ties ignored, null pairs excluded; by 9.1 an excerpt has at most one trial per alternative, so no excerpt counts twice; FAIL iff n_alt - n_ship >= TOL with TOL = 1 (that is n_alt > n_ship, the agreed rule) [PENDING DECISION L7: owner]. Every a is listed by name. A programme fails if it fails against either alternative. No exemption for thin programmes. |
| D10 | Blinding | Trial ids are positions in a seeded order, clip names carry no arm, canonical WAV headers, equal sizes, independent TPDF dither per clip. The listener is single and informed (0.1), so what is sealed is the arm of each clip and the trial order: no hash of any arm audio is committed before the sittings end; sha256(selection.json), the trial-order hash order_sha256 (B17), sha256 of the sealed key and of the kit zips are committed before listening; selection.json itself and the key are published after a VALID scoring and withheld after a DISCARD or INCOMPLETE (9.7). |
| D11 | Determinism and order | One SALT derived from the spec hash and the hash of the FINAL selection (after replacements); all randomness from seeded generators and named numpy calls (section 9); rebuild is byte-identical. Order of operations is normative (6.9). No re-selection, no re-draw, no re-run after an answer exists (9.6). |
| D12 | Null pairs and the conceal-only half | A T-C trial is null iff the keep masks of S and C are identical over the 8 groups (treatment, not sample identity: decoder state never reconverges, FC3). A null pair is two copies of the S clip. A programme is C_TESTED only if at least 3 of its excerpts have fill_slots >= 12; otherwise it has no T-C trials and the primary trial of each of its excerpts is a T-E (6.8; pending decision L1, marked in section 0). |
| D13 | Session line and disposition | Three-valued, never a bare PASS: value, coverage of halves, programmes listened k of K, unused programmes (11.6). The value is NOT_MEASURED (conceal-only half under-sampled: n informative of N_C_MIN) when the informative conceal-only excerpts of the C_TESTED programmes number fewer than N_C_MIN = 20, the excerpt count of protocol section 6, and the programme verdicts of both halves are then printed beside it (6.8, 11.6). A FAIL stands for the session; at most one follow-up in all, a new full session under a new SALT, new excerpts and the validity panel of 5.3, its reason written down before it is run, none for a failed validity gate without an owner decision (11.8, 9.7) [PENDING DECISION L11: owner]. |
| D14 | Before and after freeze | Dry run on development data with the real v3 gate: done (section 15). Pilot sitting on the development panel only after the freeze and before any registered render; one numbered amendment allowed, committed before listen-manifest.json (13.3, B16). |
| D15 | Listener | One listener who knows the policy and the hypotheses, labelled "single listener, aware of the hypotheses"; never called blind; a second listener only by owner decision, scored separately and never pooled (0.1, 12). |

## 2. Inputs: the replay interface as a field list

The generator reads only the replay outputs of ANALYSIS-SPEC section 6.2, the block manifests (ANALYSIS-SPEC 1.6) and
listen-manifest.json (2.3). It never reads IQ, never re-runs the receiver, never uses a number it computed from audio to choose
anything except the two mechanical replacements of section 6.6.

2.1 Fields.

| field | file | type | used for |
|---|---|---|---|
| counter | groups_<kHz>.csv | int | group id; T(c) = T_REF_MS + 1200 * (c - C_REF) ms (integer) only for reporting |
| window_ms, edge | groups_<kHz>.csv | int, 0/1 | window of the group; groups of edge windows are never selected |
| status | groups_<kHz>.csv | S1..S7 | eligibility, gap and fill counts (ANALYSIS-SPEC 4.2) |
| held, admitted | groups_<kHz>.csv | 0-7, bit p = phase p | held = units that exist at all; admitted = phases admitted in time (merged_in): the only units the live receiver and arm E may use |
| accepted | groups_<kHz>.csv, keys_<kHz>.npz | 0/1 | group keyed in time |
| margin8, prov | keys_<kHz>.npz (margin8 float32, +inf for idle provenance), groups csv (margin8 empty for idle; prov text / idle / empty) | float, text | the strata of a keyed group: M8HI iff margin8 >= ACCEPT_MARGIN (the replay's own field, the minimum over all eight columns, never recomputed), idle iff prov = idle (accepted without a margin, margin +inf; M8-usable, its own row, never merged into M8HI or M8LO), M8LO otherwise; M8-usable = M8HI plus idle (4.2 item 3, 6.3) |
| counters (N), ks (N,16), accepted (N), choice (N), alt_choice (N), rescue (N) | keys_<kHz>.npz | uint32, uint8, bool, int16, int16, uint8 | keys exactly as the causal replay used them; rows ONLY for complete_in groups (padding rule 4.1); accepted is the replay's rule LA (top candidate only, isolated per-candidate audit, ANALYSIS-SPEC 3.6) and is never recomputed here; choice is 0 or -1 only (the live decision of rule LA); alt_choice (offline: the first alternative 1..5 that passes the isolated audit, else -1) and rescue (1 iff choice == -1 and alt_choice >= 1 and margin5 >= ACCEPT_MARGIN, as ANALYSIS-SPEC 3.6 item 4 writes it) are printed in the reports, never accepted and never used for any decision; the generator tests rescue and never choice > 0 for a rescue, and a keys file with a row of choice > 0 (a legacy batch-format file) is refused with reason legacy_choice and counted nowhere (2.2 item 5) |
| prov, mixed_rx, rescue | groups_<kHz>.csv | text, 0/1, 0/1 | mixed_rx (a REQUIRED column; its absence is the refusal missing_column_mixed_rx, 2.2 item 6) = complete_in and not complete at any single site alone, the definition of ANALYSIS-SPEC 3.3 that ROLE1-TRUTH-SPEC uses too: a mixed-receiver group counts as complete and keyed on the merged admitted words, the generator plays the merged transport as one receiver and prints the number of such groups per excerpt and, per (block, frequency), over all complete_in groups (2.4, 6.7, 12); rescue (a group where only an alternative candidate passes) is never accepted and never used, printed only |
| counters (N), phases (N), du (N,716), held (N), in_time (N) | units_<kHz>.npz and units_<kHz>.json | int64, uint8, uint8, bool, bool | one row per (counter, phase) with at least one copy in any source; du = merged ADMITTED unit bytes after the cutoff and conflict rule of ANALYSIS-SPEC 3.3 (all zero if not held); held = the unit is in merged_in; in_time = at least one copy arrived by the cutoff; held implies in_time. The generator uses exactly the rows with held true; held must equal the admitted bits of the csv (B6). The sidecar units_<kHz>.json carries frequency_khz, cutoff {base: t_ref, D_MS: 4000, LAMBDA_MS: 0}, npz_sha256, the cell stems with the sha256 of every input, the manifest commit and the spec sha256 (ANALYSIS-SPEC 6.2). |
| window rows, programmes, edge | labels_<kHz>.json | json | per window label and transform share; programme start_utc, minutes, windows, label (edge windows never start or extend a programme) |
| spec_sha256, constants, pins, canary, frequencies.<kHz>.{valid, reasons, partial, stage, outputs, checks, totals} | report.json | json | report.json = {spec_sha256, constants: {T_REF_MS, C_REF, W_MS, D_MS, LAMBDA_MS, ACCEPT_MARGIN}, pins, canary, frequencies: {<kHz>: {valid, reasons, partial, stage, outputs: {file: sha256}, checks, totals}}} as ANALYSIS-SPEC 6.2 writes it; refusals (2.2) and the constants check; the generator copies every sha256 of outputs into selection.json |
| block span, cell list, frequencies | blocks/<block_id>/manifest.json | json | ANALYSIS-SPEC 1.6; the generator refuses a manifest that is untracked or differs from HEAD |
| version, spec_sha256, blocks: [{block_id, manifest_sha256, report_sha256}] | results/session/session-manifest.json | json | the blocks that exist, sorted by (date of B0, B0), committed by ANALYSIS-SPEC 4.9 before the generator runs; listen-manifest.json (2.3) is a subset of it |

ANALYSIS-SPEC 6.2 lists units_<kHz>.npz and the padding convention as written here (request R1 of stage 1 is closed). The hidden-solver
outputs (stage-1 request R2) are NOT produced by the replay: the generator runs the shipped solver itself, offline, on the
spans of the used programmes only (4.2).

Programmes and music windows come from `mode_mix.py` (pinned in section 3): classes ACELP 0x50-0x9F, HQ 0xF8-0xFB,
TCX20 0xFC-0xFF, windows of 300 s, a programme = a run of at least two same-label music windows
(thresholds 0.50 / 0.60 / 2000). The generator calls `mode_mix.classify` for word classes and trusts `labels_<kHz>.json`
for programme spans; it never re-labels.

2.2 Refusals (each stops the build for the named input, prints the rule, writes nothing for the owner).
1. A frequency-block (block_id, frequency_khz) whose report.json entry `frequencies.<kHz>` has valid = false (ANALYSIS-SPEC section 7, check C1, reason c1_spread:<stem>) or partial = true (the
   3 h stop of ANALYSIS-SPEC 6.4: no keys, units, groups, coverage or drift file exist for it) is not measured: the generator refuses that frequency-block with reason `valid_false` or
   `partial`, lists it with its reasons in selection.json (`refused`) and in the qualifiers of the session line, and its programmes count as unused (reason
   `frequency_invalid`) and as part of K. The refusal is per frequency-block: the other blocks of the same frequency are read and listened as usual, the session line states n of m blocks measured
   for the frequency (m = the blocks of listen-manifest.json whose manifest lists the frequency), other frequencies are unaffected, and every block of listen-manifest.json is listed either way, so a block cannot drop
   out after its numbers are seen (the sentence of the interface paragraph, A2). ROLE1-TRUTH-SPEC 3.1 refuses the same frequency-block (stage-1d decision D3-3), so a frequency a block of which it refuses is still listenable
   here in its other blocks.
2. A block whose manifest is not tracked or differs from HEAD, or whose analysis output was produced against another spec sha256 than the one pinned in
   listen-manifest.json, or whose output hashes differ from report.json.
3. Constants: report.json `constants` must carry T_REF_MS = 1795934381232, C_REF = 44000000, W_MS = 300000, D_MS = 4000, LAMBDA_MS = 0 and ACCEPT_MARGIN = 5.0, and the
   units sidecar `cutoff` must be {base: t_ref, D_MS: 4000, LAMBDA_MS: 0}: the admission cutoff is t_ref + D_MS with no safety margin (the literal plan section 5; the
   sensitivity rows of check C2 of ANALYSIS-SPEC are never read). The owner decides in ANALYSIS-SPEC [PENDING DECISION A1: owner] whether a fixed margin of 0.5 s applies
   instead; if it does, the replay and these constants change, S, C and E change with them, the SALT follows the analysis spec sha256 of listen-manifest.json, and this
   refusal reads the new constants. The generator also reads ACCEPT_MARGIN from the frozen module and asserts equality. The constants of this spec (the table at
   the head of section 6, section 9.3, the gate table of 11.2) are compiled into the generator and printed at the start of every run; test UT19 compares the printed
   table with the text of this file.
4. results/session/session-manifest.json is not committed, or a block of listen-manifest.json is missing from it or differs in manifest_sha256 or
   report_sha256.
5. Reason `legacy_choice`: a keys_<kHz>.npz with a row of choice > 0 (a legacy batch-format file; the replay writes choice in {0, -1} only, ANALYSIS-SPEC 3.6) is not accepted as input: that frequency-block is
   refused as in item 1, the file is counted nowhere and rescue is never inferred from choice.
6. Reason `missing_column_mixed_rx`: a groups_<kHz>.csv without the column mixed_rx (required, 2.1) is refused in the same way; the generator never derives mixed_rx from other columns.

2.3 Programme identity and listen-manifest.json. A programme is the triple (block_id, frequency_khz, start_utc). Frequencies
are never pooled, no programme spans blocks (ANALYSIS-SPEC 4.9). The listening session reads the programmes of every block
named in `results/listen/listen-manifest.json` = {version: 1, session_manifest_sha256, analysis_spec_sha256, blocks: [{block_id, manifest_sha256, report_sha256}],
omitted: [{block_id, reason}]}: a subset of the blocks of session-manifest.json, every omitted block named with its reason, committed before the generator runs; the
default is every block of session-manifest.json, so that the 20 excerpts of protocol section 6 can come from more than one capture night. [PENDING DECISION L13: owner]
pool all registered blocks into one listening session (recommended) or run one session per capture night; cost: per-night sessions each need 20 excerpts and
the supply of one night is probably short (FC7). The generator reads exactly the report named by report_sha256 in session-manifest.json; a second report of a re-analysed block (attempt 2 of the re-analysis after the 3 h stop, ANALYSIS-SPEC 6.4) enters nothing here [PENDING DECISION A15: owner]. Order (stage-1d decision D3-9): where the pilot of 13.3 leads to Amendment 1, the amendment commit precedes the commit of listen-manifest.json (build check B16 part d),
so that the gate values are never set after the blocks and the number of registered excerpts are known.

2.4 Casting rule, field checks and the mixed-receiver count (new at stage 1d; contract C-1 and C-5, decisions D3-1 and D3-2; fixture `keys-fields-dec4.json`). Dtypes are exactly those ANALYSIS-SPEC 6.2 writes. The
generator casts counters (uint32 on disk) to int64 and margins (float32 on disk) to float64, which is exact (a float32 widens to float64 without rounding), and tests margin8 >= ACCEPT_MARGIN = 5.0 on the float32 value as
stored, as ANALYSIS-SPEC 6.2 does; a margin in a text file is repr(float(x)) of the float64 widening and comparisons after the cast are exact: the float32 neighbour below 5.0 reads 4.999999523162842 and is M8LO, 5.0 is M8HI.
On the Dec-4 merged pair (552 keys rows, 506 accepted; FC19) the text margins are exact float32 widenings, 495 of the 506 accepted groups are M8HI, 11 are M8LO and none is idle; choice is 0 in 548 rows and -1 in 4, no accepted
group has choice != 0, rescue is 0 in all 552 rows, and one group has alt_choice >= 1 (counter 44407245: alt_choice 3, margin5 0.0438, not accepted, not a rescue; ANALYSIS-SPEC 3.6). A group is complete only if all three
phases (12 data units) are held in the merged admitted set, each unit possibly from a different receiver (min_phases = 3 on the merged set, contract C-5); mixed_rx marks the groups that are complete only through the
merge, and the count of groups with mixed_rx = 1 is called mixed_receiver (ANALYSIS-SPEC 0.7). The generator prints, per (block, frequency) and read from groups_<kHz>.csv over ALL complete_in groups, not only those of the excerpts, `mixed_receiver_all` = {mixed_receiver, complete_in}, so that a reader can judge how
much of the listened audio rests on merged receivers (6.7, 11.6); on the Dec-4 pair (6140 kHz, speech content) 1 of 552 complete groups is mixed-receiver (FC19).

## 3. Pins

Fixed by hash at the freeze (the generator recomputes at start and refuses on mismatch). Values were recomputed at HEAD
461bb952 by one script and are the inputs the dry run used (no pinned file changed since fa025fda); the full list with flags is `pins.json` in the fixtures, generated by the same script as the tables below (3.5).

3.1 Stage-1 pins (21 files).

| file | sha256 | note |
|---|---|---|
| scripts/keyed_listen.py | 6572edd3eabed863379211e28a82b24bf550a7f40e6efd6e665360a22e60d6a7 | equal to the stage-1 value; NOT equal to the live-v3 manifest line (6c60eb40...): the file gained merge code after that manifest, S behaviour on the dev span was checked identical (section 15, FC15) |
| scripts/group_key_audit.py | 595ec3b2c2965a975f1bb3e0a1ea10c1504ab3dd9dcdb22672aafd328918c2f6 | equal to the stage-1 value; equal to the repository manifest line |
| examples/dec04/scheduler/scheduler.py | 337d02d4e3346e6ec7209ab3a9103dd0473799be94b5293cfc2fe186a27b9489 | equal to the stage-1 value |
| examples/dec04/scheduler/frame_policy.py | 9e318d8ca7f0380fc6be9ef534d26feebd5df6759211d9b8321f17658188b2cb | equal to the stage-1 value |
| examples/dec03/live-v2/hidden_listen_v2.py | d405a0032fd2a236f6b54e5451d5926486f0d5b6b54c73c38d1b4aaad018ffc3 | equal to the stage-1 value; equal to the repository manifest line |
| examples/dec03/live/hidden_listen.py | ec46877ec426eefc909359439f013e173b0af82866bbbd7cb825ef0285e02cfb | equal to the stage-1 value; equal to the repository manifest line |
| examples/dec03/syn/syn_listen.py | 351adcbd0742fb2e1b48bb52f86e7ff9576669a6a3c52d76a247d931ddded9a7 | equal to the stage-1 value; equal to the repository manifest line |
| examples/dec03/v4-k64/null_summary.py | a1aaa75243eeaddd9e018049c455a2e22431f6f8271aece1da3d4a6f1dc87848 | equal to the stage-1 value |
| scripts/group_text_keys.py | 104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e | equal to the stage-1 value |
| scripts/group_store.py | 43d2658100adfe4e7a715f9b4253d497ffea2796f53cf16fd9625aa6f8dade55 | equal to the stage-1 value |
| scripts/project_evs_group.py | 370777650c91ec1bfabae1a3c4ffe3b7f9e99bdb6dc172be02fc1b7f3308be9a | equal to the stage-1 value |
| scripts/estimate_kcbs_music.py | 27e3fc660175c947c1b753beef8c0530eda46021774694c3aac3704523cdc525 | equal to the stage-1 value |
| scripts/kcbs_music_waveform.py | e31a122b3ea463a52fb5fedcbdab13fd9f9d4bb4e1e4da614669520ef79fd19e | equal to the stage-1 value |
| scripts/estimate_kcbs_speech.py | 2614db994be4afafd64e06b19369f92d2612f9df63447ca01ca8a87f8be6f67a | equal to the stage-1 value |
| models/kcbs-music-estimator-v1.npz | 5f19ee30099d7d9cc9637ed2feb30702b7b96d7d8beeb18b624e2d5c1eb8c01c | equal to the stage-1 value |
| work/evs_gcc_independent/EVS_dec | 3e81f98289a5083dbacb93ffb23524519974d5a68083f31d0d823c05ede60872 | equal to the stage-1 value; equal to the repository manifest line |
| work/phase1/streams/eval/nov27-programme.npz | 932ac6533cecbcafd72e8ee3246fed3a1fe3f5cd8b6227b9e74c816b18f53484 | equal to the stage-1 value |
| work/phase1/streams/eval/wangjaesan-02-seashore.npz | fb2e422cea76e439e5fea79f0954b8acb1cc3bc34d8c81d98830721719d4f12d | equal to the stage-1 value |
| work/phase1/streams/prior/wjs-01-happy-country.npz | 1b16350767c42c486ac11162e40c7e71a56d83017c442daccee3b1191e4a2cbf | equal to the stage-1 value |
| work/phase1/streams/prior/wjs-07-wellside.npz | 7d63330224c0cf34d70d116821e90ad9009a53c54b450ff23d5dcc3a8c840256 | equal to the stage-1 value |
| examples/dec05/m1-capture/mode_mix.py | 74d2c14ec72fcea1abd5f0d52adccfdbd989a8c6b7535cddd91a103240d522f3 | CHANGED from the stage-1 value 40c17714d6cf492e9ce2204812c6d1de4800692524570cb8e745c19e5adf83a3: comment-only edit, recorded in ANALYSIS-SPEC 6.5; output identical |

3.2 Shipped-chain pins (the shipped policy is fixed by these files and by the model, not by the names of scripts).

| file | sha256 | role |
|---|---|---|
| work/dec03-rerank/model-v3-signed-nostatic.pkl | 33327126991e8ffa0da81bc3a7094f2444cdd1007d14461b236b11de6e467c6f | v3 re-ranker model (restored from origin/data-dec03-handoff; equals examples/dec03/live-v3 MANIFEST) |
| examples/dec03/lsf-pair/lsf_joint.py | 3b6606e2caf2b2bab0ad6dca92b5bfaf688a5cb1699c65856be38e9ab91e3693 | solver chain: LSF joint search, called by hidden_listen_v2.py; equal to the repository manifest line |
| examples/dec03/lsf-pair/lsf_solve.py | 360df52393a00320d16ca0e7ca97213f9aeca984b094b830c310edf29851358f | solver chain: LSF solver module; equal to the repository manifest line |
| examples/dec03/lsf-pair/lsf_sweep.py | 588791d0fdb1c2e931914f7b18f8362b52164ad330d0a4db0f9c4376905bee75 | solver chain: LSF sweep module; equal to the repository manifest line |
| examples/dec03/lsf-pair/rerank.py | 7ddc24e360222e86c75f5eba2f54c97aa22c0b38cd5b56702cdc037154ddeb00 | the re-ranker code (loads the model); equal to the repository manifest line |
| examples/dec03/pitch-byte/pitch_solve.py | a78bdf7dfbd69d53e45e4f145e0642e152c63a36a064f5198a46aab6fa29fae1 | solver chain: pitch byte, called by hidden_listen_v2.py; equal to the repository manifest line |
| examples/dec03/pitch-byte/pitch_dev2.py | 8429d8ea052b58d6ea60e875bb1caf227a80fd8d15d39e4e15d7e935910b0da5 | solver chain: pitch module; equal to the repository manifest line |
| examples/dec03/gain-bytes/gain_solve.py | 84af0be84e67709094e9f0b29b41b84e8186296d1223dfc31ab59cfad8688a94 | solver chain: gain bytes, called by hidden_listen_v2.py (reads rom_com.c); equal to the repository manifest line |
| scripts/mask_method_params.py | 1cb1f7947a14dc69e6d9daace0cf8b7bbfd8b424ffde4068a49a3208a0e65922 | solver chain: mask parameters module; equal to the repository manifest line |
| work/devsets/devvals.npz | 1b03924fd59c0760d2a7a841b0a297386c2c3b1a78d5c8c06ffedea328a0d6e1 | DEV densities read by lsf_joint.py (restored from the data branch); equal to the repository manifest line |
| work/devsets/dev0448.npz | 1ad50661478596c03d155dfbe2a4e739546c7e94d29d532569fd765e8e520253 | DEVELOPMENT input of the dry run only, not a registered input; equal to the repository manifest line |
| work/devsets/dev1246.npz | fde67df9c4de9cd9ca629fbcdcf8bd86859c53faf519a238ebb1d04ee058376e | DEVELOPMENT input of the dry run only, not a registered input; equal to the repository manifest line |
| work/dec03-lsf/EVS_dec_lsfsweep | 7b87d9d68b5347d9c4328b88a79944a653478344e85e3abadb8a90f5aa9e27c8 | EVS decoder build read by the LSF solver (restored); equal to the repository manifest line |
| work/ref/evs/src/c-code/lib_com/rom_com.c | fa30b288027e5172242c1fff5a743383bcdb544e4571ef3815352db54a0b27e5 | EVS ROM tables read by gain_solve.py |

The EVS C source tree under `work/ref/evs/src/c-code` (the tree `gain_solve.py` reads through `rom_com.c`) is pinned by its
listing: 406 files (*.c and *.h), `sha256sum` lines with a ./ prefix sorted by path under LC_ALL=C; the sha256 of that listing
is 904308e25b220efb6e476b720f13de1c71fb8217aedf876450f925077a4cfcff (per-file hashes in `evs-c-tree.csv`). The restored
`work/dec03-rerank/rerank-cv-v3.json` (sha256 2892f08ba98b171476a97180829503b23fa265a9734e293a189509c11af85969, in both
repository manifests) is not read by the chain and is not pinned. The dev0448 and dev1246 rows of 3.2 are dry-run
inputs, not registered inputs.

3.3 Interpreters and environment (recorded in `pins.json`; the generator asserts them and refuses on mismatch, because the
solver output could differ). Decoder side, estimator and generator: `work/venv311/bin/python`, Python 3.11.18, numpy 1.26.4,
scipy 1.13.1, scikit-learn 1.5.2, threadpoolctl 3.8.0 (imported by the estimator call, which runs under `threadpool_limits(limits=1)`) and pystoi 0.4.1
(installed in that environment; no pinned path imports it, it is recorded because the environment is asserted as a whole). Solver chain: `python3` =
/usr/local/bin/python3, Python 3.13.18, numpy 2.5.3, scipy 1.18.1,
scikit-learn 1.9.1, invoked as `hidden_listen_v2.py --python python3` (the three solver scripts run under it). gcc 13.3.0
(EVS_dec_lsfsweep is a restored binary, not rebuilt). Environment of every job: `PYTHONHASHSEED=0`, `OMP_NUM_THREADS=1`,
`OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `nice -n 10`, at most 2 heavy processes. Decoder call, for every arm and every floor, made by the generator directly:
`EVS_dec -q -no_delay_cmp 32 stream.192 out.raw`. `keyed_listen.decode` is never used: it omits -no_delay_cmp, and on the same stream its output differs from the
flagged call (same length, maximum absolute sample difference 42594, stage-1b reviewer's run).

3.4 Restore without network (done once at revision; the generator only verifies). The model, `devvals.npz` and
`EVS_dec_lsfsweep` live on the already fetched local ref origin/data-dec03-handoff and were copied with
`git show origin/data-dec03-handoff:artifacts/<explicit path>` for exactly four paths (work/dec03-rerank/model-v3-signed-nostatic.pkl,
work/dec03-rerank/rerank-cv-v3.json, work/devsets/devvals.npz, work/dec03-lsf/EVS_dec_lsfsweep), no tree listing, no network. Each hash
was checked against the repository manifests `examples/dec03/live-v3/MANIFEST.sha256` and `examples/dec03/capture/MANIFEST.sha256`
(`sha256sum -c` over their work/ lines that exist: all pass). A machine without those files restores them the same way
(`examples/dec03/capture/restore_handoff.sh`); the generator never fetches.

The generator is its own module. It imports `keyed_listen` (load_transport, keyed_timeline, words, is_acelp; not `decode`, 3.3),
`group_key_audit` (write_g192, MODE_POSITIONS), `scheduler` and `frame_policy`, `project_evs_group`, the music estimator and
`mode_mix` as pinned above. It does NOT import `examples/dec05/music/listen/gaponly_listen.py` (that file is still changing); what
the GAPONLY kit did and is reused here (canonical WAV header and fixed mtime, 64-sample edge ramp for G, a seeded
trial-independent naming scheme, no rail sample) is restated in this document.

3.5 Import closure of the pin set (new at this revision; FC17, `import-closure.json`). Stage 1b found 8 repo modules, imported by pinned decoder-side code, that
no pin covered; two of them change what arm E renders. The pin set is now closed under imports: running the pinned chain under a hook that records every repo file
loaded (the solver chain and the driver on the 564-group dev0448 span, and the estimator call on 30 groups of it) loads 27 repo files, 19 of them pinned in 3.1
and 3.2 and the 8 below, which are pinned here:

| file | sha256 | why it is in the closure |
|---|---|---|
| scripts/build_evs_gcc_independent.py | d69cf9e3b5eaa514bac5edb3925227502d7b17a3ab59b940635fef781281d308 | imported by the pinned render_continuous.py |
| scripts/check_evs_origin.py | 9c62f1e7fce30215e2ada9b0a52f5c0f2e983546d52e8e9fdf5a95c0898dc556 | imported by the pinned project_evs_group.py |
| scripts/compare_evs_group.py | 632c8153c19db8b6051e0f2ee71484468536b28833e1e00259cb4ee90a8505c3 | imported by the pinned project_evs_group.py |
| scripts/evs_direct_acoustics.py | e6eb56615c6ac524da8c23379f7d11cb298ad0e13614c79441f47b91e5f7d370 | imported by the pinned kcbs_music_waveform.py: changes what E renders |
| scripts/evs_direct_tcx.py | 2160e606e501f205ed03f3fddf28de448d9f9e991b5dff4e2a3586436a94efb9 | imported by the pinned kcbs_music_waveform.py: changes what E renders |
| scripts/received_evs_packets.py | 166bd6978719ea177ae9a55937bb63588e531291f5a26c005bb65441280cb75d | imported by the pinned project_evs_group.py, which decides which octets E sees |
| scripts/render_continuous.py | 803978808649436ab494c4e6b0b5d4986a64c47161d74fdd37008313ffd71e10 | imported by the pinned project_evs_group.py, which decides which octets E sees |
| scripts/tail_fill_audit.py | e488d2448c484e082c2ee1a06d6a1a79cd7aa38abac3db7ee45da9ebf7b09123 | imported by the pinned project_evs_group.py (hash only: the source is not read for this spec) |

The other 24 repo files of the static import graph of the pinned scripts (listed in `import-closure.json`) are reachable only through lazy imports on code
paths no pinned call takes (for example the --refine-music path of estimate_kcbs_music.py, which the E call of 4.2 does not pass); no run loaded any of them.
The generator checks the closure at run time instead of trusting that list: at the end of every stage, in its own process and, through the same hook, in each
solver process, the set of loaded files under the repository must be a subset of the pin list of 3.1, 3.2 and 3.5 plus the generator's own files; a repo file
outside it stops the build with "pin set not closed" (B14, UT22). The receiver wrapper `examples/dec05/m1-capture/receiver_m8.py` (ANALYSIS-SPEC 3.12) is a pinned
file of the freeze commit that contains it: the pin script of the orchestrator fills its row in this table and in `pins.json` (until then the row is empty and the
generator refuses to build S as shipped, 4.2). If a pinned file must change after all, the change is committed before the freeze commit, with one script that
regenerates the pin tables of ANALYSIS-SPEC 6.5 and ROLE1-TRUTH-SPEC 3.12, of this section and `pins.json` in that commit. Table copies are never typed (contract C-3, stage-1d decision D3-4): that one pin script, run by the
orchestrator at the freeze commit, generates the pin tables of this section (3.1, 3.2, 3.5), the pin table of ANALYSIS-SPEC 6.5, the pin table of ROLE1-TRUTH-SPEC 3.12 and `pins.json` from the files at HEAD, and test UT19 compares the printed pins with this text and with the pin table of ROLE1-TRUTH-SPEC 3.12.
This spec keeps its own import-closed pin set (the table above and 3.1, 3.2): it is not the six hard pins of ANALYSIS-SPEC 6.5, and it does not pin the traced audit decoder `work/evs_traced/EVS_dec_traced`, which is information only in
ANALYSIS-SPEC 6.5 and report.json, is read by ROLE1-TRUTH-SPEC 3.12 for its own audit alone, and which no arm of this spec decodes with (every arm is decoded with `work/evs_gcc_independent/EVS_dec`, 3.1).

3.6 Hygiene. The generator, the scorer and the pilot builder never open anything under contrib/kcbsdrm/reference or contrib/kcbsdrm/keys, never recurse over the
repository root or over contrib/, and write no wav or flac under a tracked directory (B11).

## 4. Arms

All arms are built from the same frames: the keyed timeline of the span and the in-time units. Slots are 20 ms = 640 samples;
a group is 60 slots = 38,400 samples. A lost slot is written to the G.192 stream as a bad frame (sync word 0x6B20, length
word 0, as `group_key_audit.write_g192` does); a kept slot as sync 0x6B21, length 264, 264 soft bits (0x81 / 0x7F).
Concealment of a received-unkeyed group and PLC of a missing group are therefore the same decoder act at the stream level: a
lost frame. The decoder's concealment is what the receiver would do; no other concealment is added.

4.1 Adapter keyed directory and the padding rule. For each (block, frequency, programme) span (7.1 step 2) the generator
writes a directory in the format `scheduler.load_keyed` reads, which indexes `ks` and `accepted` positionally by the counters of
the transport:
- `transport/data_units.npz`: counters, phases, du of exactly the rows of units_<kHz>.npz with held true and counter in the
  span, sorted by (counter, phase), du bytes copied unchanged. Late units (in_time false) and conflict-dropped units never
  enter: the live receiver cannot play them and arm E may not use them.
- `keys.npz`: counters = the sorted distinct counters of that transport; `present` (N,3) bool, present[i, p] true iff the
  transport has a row (counter i, phase p). PADDING RULE (written here, by the generator, not by the replay): for a counter
  that has a row in keys_<kHz>.npz, `ks` and `accepted` are copied from that row; for every transport counter with NO keys row
  (groups that are not complete_in: S3, S4, S5) `accepted` is false and `ks` is 16 zero bytes. A key row is only ever used when
  its counter is in the transport. Assertion B6: for every counter, accepted equals the accepted bit of groups_<kHz>.csv.
- `report.json`: `transport` (path of the directory above), `first_counter` (the first transport counter, c_origin below) and `stream_sha256`
  (the sha256 of the G.192 stream `keyed_timeline(..., 'fill')` gives on this transport; `hidden_listen_v2.py` and `load_solvers`
  refuse a mismatch).
Origin rule (normative; FC16, `span-origin-lead4.json`, `span-origin-lead25.json`). The stream of every arm, every index of the span and the cut offset start at
c_origin = the first transport counter of the span, the first counter at or after c_start (7.1 step 2) with an admitted unit; this is what `keyed_timeline` does
(it starts at counters[0]). The counters c_start .. c_origin - 1 have no admitted unit; they are NOT written and NOT padded back to c_start. On the rough Dec-4 6140 kHz night 469 of the 1287 counters between the first and the last held counter
have no held unit at all (0.36, FC7), so a start counter without an admitted unit is not rare. All slot indices below are counted
from c_origin (slot 0 = word 0 of phase 0 of counter c_origin). The two possible implementations give different audio: decoding the stream from c_origin or from
c_start gives the same S decode inside the window (the leading lost frames leave the decoder in its initial state: 0 of 307,200 samples differ when the first 4 and the first 25 present counters of the development set
are removed, which puts c_origin 4 and 26 counters after c_start), but a FLOOR(S) draw with the same seed differs (slot i of the draw is slot i of the stream: 270,438 samples of the floor clip differ in the first case,
214,135 in the second) and so does the E placement (ticks counted from another origin); a window cut at (c0 - c_start) * 38400 from the c_origin stream is a different
window. Counters after c_origin with no admitted unit are not in the transport either; the timeline writes lost frames for them. c_origin <= c0 for every window
(the first group of a window is S1). Test UT21 builds spans whose first 4 and first 25 present counters have no admitted unit and compares a shifted and a padded
implementation on the cut, the E ticks and the FLOOR(S) slots.

4.2 The shipped arm S in full.
1. Config: `frame_policy.Config()` = gate 'v3', role1_gain None (auto: on, because the gate is not none); the v3 acceptance
   threshold of the pinned scheduler (confidence >= 0.7) is not changed.
2. Solver, run by the generator (not by the replay): on each span's adapter directory the generator runs, with the environment of
   3.3, `hidden_listen_v2.py KEYED_DIR OUT --model work/dec03-rerank/model-v3-signed-nostatic.pkl --python python3 --policies base`,
   which calls `lsf_joint.py`, `pitch_solve.py` and `gain_solve.py`, and then `scheduler.load_solvers(OUT, stream_sha256,
   V3_MODEL, 'v3', n_live)` and `scheduler.schedule(K, Config(), lsf, pitch, gain)`. The solver runs on the spans of the used
   programmes only; never on a whole night and never during selection (selection needs no solver output, 6.3). The model sha256
   goes into the key. If any pin of 3.2 or 3.3 is missing or differs there is no PROXY mode: the generator stops with "shipped
   policy not buildable" (test UT15); it never falls back to gate none, because the arm would be mislabelled "shipped".
3. The receiver wrapper (frozen protocol section 7: the full eight-column margin gates every use of role-1 bytes; rule RF of ANALYSIS-SPEC 3.12, marked in D1).
   The pinned `scheduler.py` and `keyed_listen.keyed_timeline` fill role 1 with ks[11..15] in every accepted group and the pinned solver builds role-2 and role-3
   words on top of them; they do not implement the gate. Conformance is a receiver change dated 2026-12-05, made in the new module
   `examples/dec05/m1-capture/receiver_m8.py` of the orchestrator, which wraps the output of the pinned scheduler (no pinned file is edited; the module is pinned, 3.5).
   The generator applies the wrapper to the output of `scheduler.schedule`: for every counter that is accepted and not M8-usable (M8LO: margin8 < ACCEPT_MARGIN and
   provenance not idle), every slot with role 1 and treatment FILL, every slot with role 2 and treatment SOLVED and every slot with role 3 and treatment SOLVED becomes
   CONCEAL (keep cleared). M8-usable groups (M8HI or idle provenance) are untouched; role 0, exact on ks[0..10], is never touched. The wrapper takes `accepted` from the
   replay (rule LA of ANALYSIS-SPEC 3.6: top candidate only; it never recomputes acceptance and never reads alt_choice or rescue).
   Reason, measured at stage 1c (FC18): the LSF solver anchors its likelihood on the nearest exact ACELP frame of role 0 or role 1 within three frames, so the solved key
   pair of role 3, like that of role 2, rests on the role-1 bytes ks[11..15] as well (stage 1b had kept role 3 as resting on role 0 only). With the role-1 key bytes made
   wrong in the 16 groups that carry all 155 SOLVED slots of the dev0448 span, 98 SOLVED slots change (67 of role 2, 31 of role 3) and 25 of the 155 stop passing the v3 gate;
   on a 77-group slice the effect stays inside the perturbed group (4 of the 6 solver records of the 5 perturbed groups change, 0 of the 49 records of every other group,
   the neighbours at offsets 1 and 2 included), so the group-local rule is sufficient and no cross-group residual is left to disclose. With the wrapper the scheduled
   slots of the perturbed and the unperturbed runs are identical in both perturbation runs (0 slots differ; without it 189 slots differ in keep or content, 25 of them in
   the keep decision, in the 16-group run, and 16 role-1 fill slots in the 23-group run, in which no SOLVED slot lies), which shows that the slots left after the wrapper do not depend on ks[11..15] of the perturbed groups in those two runs (an observation on
   one span, not a proof about every path of v3; the dependence that exists is the one named above, through the solver). Gating the inputs of the listener in the wrapper is not a change to listener v3: v3 and the pinned scheduler keep their pins and receive the
   same interface (a key and an accepted flag per group); the wrapper conceals slots after the fact (test UT23). Until the wrapper exists the generator refuses to build S
   as shipped (3.5); a receiver without it prints "receiver as built: role-1 fill not gated on margin8" and is not the arm S of this spec. Figures made before this
   change, the 0.699 and 0.750 development scores and the Dec 4 renders, used the loose fill (accepted only) and are quoted as such wherever they appear; the effect is
   expected to be small (11 of 506 Dec-4 S1 groups, 2.2 percent, are M8LO). Pending decision L8 (marked in D1): apply the wrapper to arm S (recommended: yes, the protocol text and
   the contract say so) or keep the shipped receiver's accept-only fill; cost of ungated: S would play role-1 bytes the protocol does not allow and role-2 and role-3 words
   that rest on them (about 2 percent of keyed groups, 330 solvable words of 15180 on Dec 4), and S and C would differ in M8LO groups by an unlicensed fill; cost of gated:
   S is the policy as it should ship, not as the pinned code ships today, until the wrapper exists.
4. Reports: whether or not the wrapper changes anything, selection.json and the scorer output print per excerpt and per programme `fill_m8lo` (role-1 ACELP-class slots of
   M8LO groups: what the ungated receiver would have filled), `m8lo_removed_fill` and `m8lo_removed_solved` (by role, {2: n, 3: n}: what the wrapper removed) and the counts
   S1_m8hi, S1_idle and S1_m8lo of the excerpt groups.
5. The ROLE1 read-out rule RR (contract C-8) is a report sentence only: it does not change the policy table of protocol section 1 until the owner amends the protocol. Arm S has role-1
   fill in M8-usable groups whatever the ROLE1 RR result [PENDING DECISION X4: owner]; the session line (11.6) prints `rr_result` and `rr_sentence` of the same frequency, read from
   `role1_truth_<kHz>.json` (ROLE1-TRUTH-SPEC 6.9), beside it when that file exists, and says that the file is absent when it does not. The generator reads nothing else from it and no
   arm depends on it.

| arm | what it is | treatment of each slot |
|---|---|---|
| S shipped | `scheduler.schedule(K, Config(), lsf, pitch, gain)` followed by the wrapper of 4.2 | the shipped decision table of protocol section 1: role 0 of a keyed group EXACT; role 1 ACELP FILL (j0-j4 exact, the rest copied from the role-0 word before it, plus solved gain bits where solved) in M8-usable groups; roles 2 and 3 ACELP SOLVED if the v3 gate passes, in M8-usable groups only; everything else, every received-unkeyed group and every missing group CONCEAL |
| C conceal-only | S with FILL and SOLVED slots turned into CONCEAL | role 0 of a keyed group EXACT; everything else lost. Same keep mask as S minus the slots whose S treatment is FILL or SOLVED. This is `keyed_timeline(..., role1='conceal')` with the solved words also removed. |
| E estimator-alone | the pinned music estimator on the clear octets only | the call, as in the reference prototype (FC4, FC5): for every transport counter c in order and every phase p with a held unit, `values, received, direct = projected_octets(du[p], np.ones(4, bool))` (`from project_evs_group import projected_octets`), tick = 3 * (c - c_origin) + p, the rows collected into a proj.npz with `ticks` (int64), `direct_octets` (uint8) = values and `direct_octet_mask` (bool) = direct; then `with threadpool_limits(limits=1): info = MUS.render(proj_npz, outdir, load_model(MUS.MODEL), iter_run, MUS.digest(MUS.MODEL))` with `import estimate_kcbs_music as MUS`, `from kcbs_music_waveform import iter_run, load_model`, `from threadpoolctl import threadpool_limits`; the music refinement is not used (the `--refine-music` option of the estimator's own command line has no counterpart: no refinement argument is passed). Contiguous runs are rendered, gaps and missing words are silence (as in E3 arm b). No key, no exact word, no concealment is used. The estimator renders every slot of the received units, including the role-0 words S plays exactly. Rendered on the whole span and cut (partition invariance with +-5 groups of context also held, FC4, and is build check B9). |
| G gap-only | CLOSED | not built: the estimator is retired as an M1 gap fill (protocol section 4 as amended at da5538d3; GAPONLY: conceal above estimator in 4 of 4). Its stage-1 definition is dropped from this text; adding the arm back would be a numbered amendment. |
| FLOOR(S) | S with extra loss | keep_F = keep_S & (rng.random(n) >= Q_S) with Q_S = 0.80, rng = `np.random.default_rng([20261205, 41, flo_index])`, n = the number of slots of the decoded span counted from c_origin (prefix property: rng.random(n)[:m] equals rng.random(m)), flo_index = the 0-based index of the window in the pass-1 list of 6.9 step 2; decoded from c_origin to the window end (a kept slot is kept iff its draw is >= Q_S) |
| REF | the panel stream decoded with every frame good | development truth, panel only; the whole stream is decoded and the window cut |
| S_dev | the shipped policy on a clean stream | panel stream frames with only role-0 slots kept (slot index mod 4 == 0), whole stream decoded; what S and C give on pure transform music when every group is keyed |
| FLOOR(R) | REF with extra loss | keep = rng.random(n_slots) >= Q_R with Q_R = 0.90, rng = `np.random.default_rng([20261205, 42, panel_index])`, n_slots = the number of slots of the whole panel stream, panel_index = 0-based index in the list of 5.1 (a candidate window is evaluated with the index it would receive; attempt 2 uses the list of 5.3 and `np.random.default_rng([20261205, 45, panel_index])`), whole stream decoded, window cut |

C is identical to S wherever S has no FILL or SOLVED slot, but the two audio clips are NOT sample-identical after the first
differing slot of a span: the decoder state never reconverges (4.3). On pure transform music S and C have the same keep mask
nearly everywhere: role 1 TCX20/HQ is concealed by policy and roles 2 and 3 of transform words are concealed by policy
(protocol section 1). This is a property of the shipped policy, not a defect of the test, and it is measured: FC3, FC6.

4.3 Null by treatment (replaces sample identity). A T-C trial is NULL iff keep_S and keep_C are identical over the 480 slots
of the excerpt (equivalently: no slot of the excerpt has S treatment FILL or SOLVED after the wrapper). Null is a property of the window, evaluated per window in step 3 of 6.9, before any replacement and before C_TESTED is known (6.6). The test uses keep masks,
never audio, because after any earlier FILL or SOLVED slot of the span the S and C decodes differ in decoder state even where
the treatment of the window is identical: on dev0448, of 220 windows after the first keep difference, 41 have identical S and
C keep masks and 0 of the 41 are sample-identical (error energy of S minus C is 0.2 dB of the window energy at the median, 0.4 dB
at most; FC3). For a null trial the pair is built from TWO COPIES OF THE S CLIP with independent dither streams; the decoded C
clip is never used. Consequences: (a) a null pair is a designed identical pair, listed in the key with null true, reported
descriptively beside G3 and never counted for or against C (11.2, 11.3); (b) in a non-null pair the two clips differ by the
FILL/SOLVED slots AND by decoder-state propagation of those slots through the rest of the span (12); (c) the scorer reports per
programme the number of T-C trials whose treatment differs: only those are informative.

## 5. Hidden reference and floor anchor

Protocol section 2: every listen embeds a hidden reference and a deliberately-broken floor anchor; floor not last or
reference not near the top discards the listen. Plan section 8 turns that into pair trials: reference vs floor
(reference must win), shipped vs floor (floor must lose), reference vs shipped (reference should not lose), identical
clips (must be "can't tell").

The problem: the registered broadcast has no truth. The hidden bytes of roles 1 to 3 are not recoverable, and the
only exact audio is the role-0 words. A "reference" excerpt of registered content therefore cannot exist. Options:

| option | what | for | against |
|---|---|---|---|
| A (recommended, frozen default) | Development-truth panel: 10 windows of 8 groups from 4 development streams (all frames known): REF = full decode; S_dev = role-0 only; FLOOR(R) = 90 % frame loss. Validity trials VF-R and VR on the panel; VF-S and VI on registered S. | exact reference, same decoder, same clip format, zero dependence on the capture | not the broadcast content; the listener may find the panel easier or harder than the registered music; validity only |
| B | A plus a broadcast truth for the registered excerpts, if one is ever obtained (a lossless or HLS reference aligned to the same counters) | reference on the real content | does not exist now; alignment and codec path unknown; cannot be a freeze dependency |
| C | No reference | none | violates protocol section 2 as written |

L3: accept option A as the substitute for a broadcast reference and floor (recommended;
costs above). The report says exactly what option A is: "The validity trials show this listener can tell reference from floor on development material through the
same chain. No true audio exists for the broadcast excerpts, so preferences there are between arms only, with no absolute anchor." The development streams are the four pinned files of section 3 (nov27 programme, seashore, happy, well); their
provenance is that of docs/CREDITS.md (recordings named there); the clips are never committed.

5.1 The registered panel (normative list; computed once, 0-based indices). The lists below are the output of the rule that
follows, applied once, by sequential reading. The LIST, not the rule, is normative; the rule is kept so that a test (UT5) can
regenerate and compare it (fixtures `panel-registered.csv`, `panel-eligible-starts.json`, `panel-registered-skips.json`). Group indices
are 0-based positions of the first of the 8 groups in the stream.

| index | window id | source | start group (0-based, first group of 8) |
|---|---|---|---|
| 0 | pw00 | nov27 | 5 |
| 1 | pw01 | seashore | 5 |
| 2 | pw02 | happy | 5 |
| 3 | pw03 | well | 5 |
| 4 | pw04 | nov27 | 15 |
| 5 | pw05 | seashore | 25 |
| 6 | pw06 | happy | 15 |
| 7 | pw07 | well | 15 |
| 8 | pw08 | seashore | 35 |
| 9 | pw09 | happy | 25 |

Mean over the ten windows (FC9): rms REF -23.65 dBFS, S_dev -25.21, FLOOR(R) -29.82; LSD against REF: S_dev 9.27 dB, FLOOR(R)
21.91 dB; no rail sample in REF, S_dev or FLOOR(R) of any listed window. The window ids pw00..pw09 are the 0-based indices;
trial ids and `excerpt_or_panel_id` use them.

The rule (regeneration only). Sources in this order: nov27, seashore, happy, well. For each source, candidate windows start at
groups g = 5, 15, 25, ... (stride 10) with g + 8 <= number of groups in the stream. A candidate is eligible if at least 95 % of
its 480 words have mode byte >= 0xF8 (music) and at least 90 % of the 20 ms frames of REF in the window have energy above the
activity threshold (sum of squares of the 640 samples > 640 * (32768 * 10^(-60/20))^2, i.e. above -60 dBFS rms). The eligible
starts are in `panel-eligible-starts.json` (nov27 5, 15; seashore 5..115; happy 5..85; well 5..85). The panel takes the
k-th eligible window of each source in turn (k = 0, 1, ...; sources in order; a source that has no k-th window is skipped in
that turn) until 10 windows. A taken candidate must have no rail sample (-32768 or 32767) in the window of REF, S_dev or
FLOOR(R); FLOOR(R) is drawn for the candidate with `panel_index` = the number of windows already taken (the index the candidate
would receive); a candidate with a rail sample is skipped and the next eligible start of the SAME source is tried in the same
turn. One skip occurred: seashore start 15 (index 5 would have been its index; 5 rail samples in FLOOR(R)); seashore start 25
was taken in its place.

5.2 The pilot panel (normative list; development use only, never shares a window with 5.1). Rule: the same procedure from the
END of each source's eligible list (the highest start first), sources seashore, happy, well only (nov27 is too short), 12 windows,
FLOOR(R) draws with seed tag 43 (`default_rng([20261205, 43, panel_index])`); no candidate was skipped
(`panel-pilot-skips.json`). Window ids pp00..pp11. The pilot windows are reused across trial kinds on purpose (pp00..pp05 feed both PF-R and PF-S,
pp06..pp11 feed both PR and PI, 13.3): the pilot checks the listener, not the arms, and the reuse changes no computed number.

| index | window id | source | start group (0-based, first group of 8) |
|---|---|---|---|
| 0 | pp00 | seashore | 115 |
| 1 | pp01 | happy | 85 |
| 2 | pp02 | well | 85 |
| 3 | pp03 | seashore | 105 |
| 4 | pp04 | happy | 75 |
| 5 | pp05 | well | 75 |
| 6 | pp06 | seashore | 95 |
| 7 | pp07 | happy | 65 |
| 8 | pp08 | well | 65 |
| 9 | pp09 | seashore | 85 |
| 10 | pp10 | happy | 55 |
| 11 | pp11 | well | 55 |

Pilot FLOOR(S_dev) (used by trial kind PF-S, 13.3): `panel-pilot-floor-sdev.csv`: at Q = 0.80 the level against S_dev is -8.1 dB at the
median and the LSD 32.3 dB; at Q = 0.50 -2.8 dB and 12.7 dB; no rail sample in any of the 24 clips.

Floor choice (L5; values final only after the pilot of 13.3). The floor is a frame-loss floor, not noise: it keeps the content
and the decoder's own artefacts and degrades the same way the arms degrade, so rejecting it shows the listener can rank
concealment quality. Q_R = 0.90 on REF gives, on the registered panel, about -6.2 dB level and an LSD of 21.9 dB against REF
(FC9). Q_S = 0.80 on registered S gives, on the real-gate dev S, a median level of -13.8 dB against S and an LSD of 24.4 dB
(FC13: 20 windows; stage 1 quoted -13.5 dB and 23.7 dB on the proxy), the same size of spectral damage as the panel floor; the level
offset is a loudness cue the pilot must confirm does not make the floor trivial in a way the real arm differences are not.
Alternative floors (noise at matched rms as in GAPONLY, a low-pass anchor) were considered and are not built; Q_S = 0.50
(level -8.5 dB, LSD 11.5 dB, FC13) is the one fallback value the amendment of 13.3 may choose.

5.3 The follow-up panel (attempt 2 of 9.7; normative list, development use only; stage-1d decision D3-9). The one follow-up session must not repeat the validity trials of the first on the same ten development
windows: key.json of attempt 1 is published after a VALID session and FLOOR(R) of 5.1 does not depend on the SALT, so a follow-up on the panel of 5.1 would play the same REF, S_dev and FLOOR(R) clips a second time and
its validity lines would be memory-assisted. Attempt 2 therefore uses the list below. The rule (regeneration only; fixtures `panel-attempt2.csv`, `panel-attempt2-skips.json`, test UT5): the procedure of 5.1 over the
eligible starts that belong neither to 5.1 nor to 5.2, FLOOR(R) with the seed tag 45 (`default_rng([20261205, 45, panel_index])`, panel_index = the 0-based index in this list), a candidate with a rail sample in REF, S_dev or
FLOOR(R) skipped; if fewer than 10 windows are found the list is completed with the windows of 5.2 in pilot order (the rail rule as in 5.1, with the index the window would receive). Of the 32 eligible starts 10 belong to 5.1
and 12 to 5.2; the other 10 give 9 windows, because happy start 45 has 47 rail samples in S_dev and is skipped (FC19), and the list is completed with pp00.

| index | window id | source | start group (0-based, first group of 8) | heard before |
|---|---|---|---|---|
| 0 | pa00 | seashore | 15 | no |
| 1 | pa01 | happy | 35 | no |
| 2 | pa02 | well | 25 | no |
| 3 | pa03 | seashore | 45 | no |
| 4 | pa04 | well | 35 | no |
| 5 | pa05 | seashore | 55 | no |
| 6 | pa06 | well | 45 | no |
| 7 | pa07 | seashore | 65 | no |
| 8 | pa08 | seashore | 75 | no |
| 9 | pa09 | seashore | 115 | yes: pp00 of the pilot (5.2) |

Mean over the ten windows (FC19): rms REF -21.52 dBFS, S_dev -23.19, FLOOR(R) -27.21; LSD against REF: S_dev 9.39 dB, FLOOR(R) 22.86 dB; no rail sample in REF, S_dev or FLOOR(R) of any listed window. The panel of attempt 2 is
disjoint from that of attempt 1 in all ten windows. One window was heard in the pilot, so the supply does not allow ten windows heard nowhere before, and the validity lines of attempt 2 carry the label "memory-assisted:
1 of 10 panel windows were heard in the pilot" (`panel_fresh` = 9 in key.json and listen-result.json); G1, G2 and G3 keep their values and the label is printed beside them, so a pass of those lines is read in that light.
The window ids pa00..pa09 are the 0-based indices; trial ids and `excerpt_or_panel_id` of attempt 2 use them.

## 6. Excerpt selection (frozen rule)

Constants (all compiled into the generator, printed at every start, compared with this table by test UT19):

| constant | value | constant | value |
|---|---|---|---|
| WG | 8 groups per excerpt | MIN_PER, MAX_PER | 3, 8 excerpts per programme |
| MIN_SEP | 25 groups between window starts | P_MAX | 6 programmes |
| MIN_S1 | 4 S1 groups per excerpt | MIN_C_INFO | 3 (6.8) |
| TR_MIN | 0.80 transform share | N_EX | 20 (protocol section 6) |
| GAP_MIN | 60 words | N_BUILD_MIN | 10 |
| FILL_MIN | 12 slots | POOL_MAX | 4 replacement windows per programme |
| SILENCE_DBFS | -50 | ACTIVE_DBFS | -60 |
| E_TARGET | 10 (9.1) | RE_MIN | 2 (9.1) |
| N_C_MIN | 20 (= N_EX; 6.8, 11.6) | | |

dBFS in this spec is 20 log10(rms / 32768) for int16 samples (SILENCE_DBFS, ACTIVE_DBFS and every level quoted). P_MAX = 6 because 6 x MIN_PER = 18 <= N_EX = 20 (with 7
programmes the minimum could not be met); the number of trials (N + extras + 20, 9.1) depends on the number of C_TESTED programmes, not on P_MAX. N_BUILD_MIN = 10 is the
least N for which the validity excerpts VF-S (4) and VI (6) can be disjoint; it is a build minimum, not a verdict threshold, and it is tested twice: in pass 1 and again
after the last replacement (6.6, B18).

6.1 Units of selection. A programme is the triple (block_id, frequency_khz, start_utc) taken from the `programmes` of
`labels_<kHz>.json` of a block of listen-manifest.json (2.3) whose frequency-block is not refused (2.2): every programme whose label
begins with `music-` (music-TCX-heavy, music-HQ-heavy, music-mixed; the labels of `mode_mix`). Frequencies and blocks are
never pooled. Programme counter span (integers, no floats): start_ms = 1000 * start_epoch of `start_utc`; c_lo = C_REF +
(start_ms - T_REF_MS + 1199) // 1200 (Python floor division, i.e. ceil((start_ms - T_REF_MS) / 1200) as in ANALYSIS-SPEC 1.4);
c_hi = c_lo + 250 * windows - 1, windows = the programme's `windows`. Every programme is made of windows that mode_mix accepted as music (at least 2000 received
words in the window, at least two same-label windows in a row), so the session hears well-received music only. The wording that goes with every figure derived from it,
here and in the report [PENDING DECISION A4: Mythos]: "Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with at
least two such windows. Music heard through weaker reception is not in this row; N of M music windows qualified." N and M are the `music_qualified` {n, m} of ANALYSIS-SPEC 4.4
for the frequency (summed over the MEASURED blocks of listen-manifest.json, printed per frequency beside with the n of m blocks measured, 2.2 item 1; M counts the music windows by the unrounded transform share exactly as
`mode_mix.label` does, the printed share rounds), written in the same table cell or line as the figure (11.6).

6.2 Eligible window. A start counter c0 with c_lo <= c0 and c0 + 7 <= c_hi such that, for the 8 groups c0 .. c0 + 7:

1. no group lies in an edge window;
2. every group has status S1, S2 or S5 (no S3, S4, S6, S7: an excerpt never contains a late group or a missing one);
3. at most one group is S5;
4. the first group c0 is S1;
5. at least MIN_S1 = 4 groups are S1;
6. transform share >= TR_MIN: (number of words of class HQ or TCX20) divided by (number of ALL words) over the admitted
   units (rows with held true) of the 8 groups is at least 0.80 (the excerpt is music, not a speech stretch inside a programme;
   class by `mode_mix.classify` on the mode bytes at `MODE_POSITIONS`). The two word classifications differ on the modes 0xE8-0xF7: `mode_mix.classify`
   puts them in class `other` (they do not count as transform in this share, which errs on the safe side), `frame_policy.mode_class` treats every index >= 29
   (0xE8-0xFF) as TCX20/HQ for the policy; the number of such words, class `other` with a mode byte in 0xE8-0xF7 over the admitted units of the S1 and S2 groups of the excerpt (the scope of ANALYSIS-SPEC 4.3 per row, applied to the 8 groups;
the units of the one S5 group an excerpt may hold are not counted here although they count in the transform share above), is printed per excerpt as `other_e8_f7` (contract C-6) and changes no decision; it is comparable with the
per-window count of ANALYSIS-SPEC 4.3 only as a count over those groups.

M8HI or M8LO does not affect eligibility.

6.3 Quantities computed from replay output without listening and without the solver (the "concentrated on gap stretches where the
arms differ" quantities):

- gap_words(c0) = 60 * n_S2 + 20 * (admitted units in the S5 groups). These are received words of groups that were not
  keyed: exactly the words where S conceals and E renders, so the places where those two arms differ. Missing words
  are not counted (S PLC, E silence: both audibly empty).
- fill_slots(c0) = FILL SLOTS ONLY: the number of slots with role 1 (word index mod 4 == 1; word w = 20 p + j, role = w mod 4)
  in the S1 groups of the window that are M8-usable (accepted and margin8 >= ACCEPT_MARGIN, or idle provenance) and whose mode byte is of class ACELP or
  INACTIVE (0x50-0x9F, `frame_policy.mode_class` in {acelp, inactive}); in an S1 group every unit is admitted, so the donor
  condition (the role-0 word before it was received) always holds. These are the slots where S and C differ through the role-1
  fill. fill_m8lo(c0) is the same count over the M8LO groups (reported, never used to rank). SOLVED slots (roles 2 and 3, v3 gate)
  need the solver output, so they are NOT used in selection: they are counted after rendering (`solved_slots`, by role) and
  reported in selection.json and in the scorer output. Review change 3 asked for exactly this split.

6.4 Ranking. Eligible windows of a programme are sorted by the tuple
(0 if gap_words >= GAP_MIN and fill_slots >= FILL_MIN else 1, 0 if gap_words >= GAP_MIN else 1, -gap_words,
-fill_slots, c0), ascending. The list is walked in that order and a window is taken if its c0 differs by at least
MIN_SEP from every window already taken (so excerpts are at least 17 groups = 20.4 s apart). The taken windows are
the programme's selectable list L_p, in rank order, n_p = len(L_p); rank = 0-based position in L_p.

6.5 Allocation.
1. Candidate programmes: those with n_p >= 1, ordered by the key (0 if n_p >= MIN_PER else 1, -minutes, start_utc, block_id,
   frequency_khz), ascending. This is the order of step 1.
2. Reservation: for each label family in the order music-TCX-heavy, music-HQ-heavy, music-mixed, the first candidate of that
   label in the order of step 1, if any, is reserved. Reserved programmes are used (this is what keeps a short HQ-heavy programme,
   which protocol condition 5 needs, from being dropped by the ordering by minutes: allocation-examples.json, case A).
3. Walk the candidates in the order of step 1 and add programmes not yet used until P_MAX are used.
4. a_p = min(n_p, MIN_PER) for each used programme (thin programme: n_p < MIN_PER, flagged `thin`, still judged by the same
   rule in section 11).
5. While sum a_p < N_EX: give one more excerpt to the programme with the smallest a_p among those with a_p < min(n_p, MAX_PER)
   (ties: the order of step 1); if none is left stop.
6. The excerpts of a programme are the first a_p windows of L_p. Programme index 0.. = the used programmes in the order of step 1.
7. Unused: every programme with n_p = 0 (reason `no_selectable_window`), every candidate beyond P_MAX (reason `beyond_P_MAX`) and every
   programme of a refused frequency-block (reason `frequency_invalid`) is listed in selection.json and in the qualifiers of the session
   line (11.6). K of the session line = the number of music programmes in the labels files of the blocks of listen-manifest.json,
   refused frequency-blocks included.

Shortfall rule: if sum a_p < N_EX nothing is relaxed (no threshold is lowered, no window added). Protocol-literal reading
(orchestrator decision; the frozen protocol, section 6, requires at least 20 excerpts): with N_BUILD_MIN <= total < N_EX the session may
still be built, run and scored, but it is labelled SUPPLEMENTARY, every programme verdict is printed with that label, and
CONDITION2_LISTEN reads NOT_MEASURED ("fewer than the 20 excerpts protocol section 6 requires"); with total < N_BUILD_MIN, tested in pass 1 and again after the last replacement of 6.6 (B18), there is
no session and condition 2 reads "not measured on this capture". Pending decision L9 (marked in section 0): the alternative is a numbered
protocol amendment that admits 12 to 19 excerpts; cost of the literal reading: a short supply of music (FC7: about 0.8 selectable
windows per airtime minute on a rough night) can leave condition 2 unmeasured; cost of the amendment: a smaller listening test
than the protocol text says. The allocation is printed whatever the outcome (selection report).

6.6 The two mechanical replacements (fixed now, the only places audio enters selection) and the replacement pool.
- Pool: for each used programme, the windows of L_p after its first a_p, in rank order, at most POOL_MAX = 4. Every window of
  L_p is at least MIN_SEP from every other, so any pool window respects the separation.
- Near silence: an excerpt whose S clip (cut, before fade and dither) has rms below SILENCE_DBFS = -50 dBFS over the 8 groups is
  dropped (a pair of near-silent clips is not a listening test, and E fabricates energy there, FC5).
- Rail: an excerpt with any sample at -32768 or 32767 before dither in S, in E after the gain of LR1, in its FLOOR(S) clip, or in C when the keep masks of S and C
  differ in that window (not null, 4.3) is dropped (V8 of the GAPONLY kit). Not null is a property of the window, evaluated per window before C_TESTED is known (6.8), so
  the test also applies to a window of a programme that turns out C_NOT_TESTED, whose C clip is then never played. The panel windows were checked once (5.1).
- A dropped excerpt is replaced by the first pool window of the same programme, in rank order, that is not used and does not itself
  fail the two tests (all pool windows are rendered in 6.9 step 3 so this is decided before the SALT exists). If the pool of the
  programme is empty the programme keeps fewer excerpts and the allocation is not redone; the total may fall below 20, with the
  consequence of the shortfall rule above.
- After the last replacement the total is recomputed: below N_BUILD_MIN = 10 the build stops with NOT_MEASURED and no session, because VF-S (4) and VI (6) could no longer be
  disjoint (B18); nothing is written for the owner.
Every replacement is written to selection.json with its reason (`near_silence` or `rail`) and the c0 it replaced. Nothing else may
remove or swap an excerpt. A dither-only rail sample (a sample that reaches the rail only through the dither of 9.5) is not a
replacement reason: the clip is re-drawn (9.5).

6.7 Output: `results/listen/selection.json` (FINAL, after the replacements; written at 6.9 step 5; only its sha256 is committed before
the sittings, the file is published with the key after a VALID scoring, 9.7): per excerpt id, block_id, frequency_khz, programme index and
start_utc, c0, c_origin of its span, the 8 status letters, gap_words, fill_slots, fill_m8lo, rank, flo_index, solved_slots (role 2, role 3), eligible_slots (role 2, role 3: the slots of those roles whose mode byte is of class ACELP, 0x50-0x9F, in the M8-usable S1 groups of the 8; the denominator of the N3 sample below), m8lo_removed_fill,
m8lo_removed_solved (by role), padded_groups (groups of the 8 with no admitted unit), mixed_receiver (the groups of the 8 with mixed_rx = 1), other_e8_f7 (scope: 6.2 clause 6), s_rms_dbfs,
null_c (true/false, null for a C_NOT_TESTED programme), replacement reason and replaced c0 or null; per programme block_id, frequency_khz, start_utc, label, minutes,
n_eligible (stride 1), n_selectable, a_p, thin, c_tested (6.8), span_groups, span_s1, span_solved ({2: n, 3: n}, the SOLVED slots by role over the whole rendered span
after the wrapper; a count of the rendered spans, not the N3 sample below), the pool windows with a used flag, the
unused list with reasons; per session total, supplementary flag, refused frequency-blocks with reasons, per frequency the n of m blocks measured and, per (block, frequency), `mixed_receiver_all` = {mixed_receiver, complete_in} over all complete_in groups of
groups_<kHz>.csv (2.4), n3_solved_sample = {solved, eligible} (the N3 sample: the sum of solved_slots and the sum of eligible_slots over the excerpts, n solved of n eligible slots; it is a sample over the excerpt windows that have a kit,
outside every coverage sum, the number from which ANALYSIS-SPEC 4.4 reads N3_solved [PENDING DECISION X2: Mythos]; it is reported only in the session line, as `listen.n3_solved_sample`, and is never written to report.json), sha256 of every
replay file read, spec sha256, the pins digest and `render_log` (the UTC start time of every registered span render, B16). The public hash reveals nothing about arms or order; the file itself says which T-C trials are
null and would let the listener infer that most S-versus-C pairs are identical (a bias toward tie and PASS), which is why it is withheld until after scoring (review change 12).

6.8 C_TESTED programmes (L1). After the replacements a programme is C_TESTED iff at least MIN_C_INFO = 3 of its excerpts have fill_slots >= FILL_MIN = 12 (the
rendered FILL count equals fill_slots, B7); otherwise it is C_NOT_TESTED. C_TESTED is decided after the replacements, and the rail test of C (6.6) is applied before it is
known: this order is normative. A C_NOT_TESTED programme gets no T-C trials: the primary trial of each of its excerpts is a T-E (9.1), the programme's C half reads
C_NOT_TESTED, and the session line counts it (11.6). A C_TESTED programme gets a T-C primary trial for every excerpt; those whose keep masks are identical are null (4.3) and
are listened to as designed identical pairs. Options of L1: (a) as written: drop the T-C trials of programmes with fewer than 3 informative excerpts and test E there
(recommended; Mythos agrees: drawing T-C excerpts from lower transform-share windows would change the population to make the trial informative, which is selection, and a
reported null is acceptable only as a supplementary line); (b) draw the T-C excerpts of such programmes from windows of transform share >= 0.50 inside the programme
(these have more role-1 ACELP fill, but they are more speech-like and not what a music night's typical window is); (c) keep the C half on every programme and report the
null result (the half costs listening time and can only give null or noise pairs on TCX- and HQ-heavy music: dev0448 TCX-heavy programme, 0 of 257 eligible windows with
fill_slots >= 12, FC6).

The conceal-only half needs enough informative excerpts to give a verdict (stage-1d decision D3-5, L1). An excerpt is informative for the C half when it belongs to a C_TESTED programme and its T-C trial is neither null (4.3) nor void
(11.3); n_info is their number over the session. N_C_MIN = 20 is the excerpt count of protocol section 6 (N_EX), kept for the shipped-versus-conceal question: CONDITION2_LISTEN reads NOT_MEASURED (conceal-only half under-sampled:
n informative of N_C_MIN) when n_info < N_C_MIN, whatever the E half says (11.6). Said plainly: with N_C_MIN = N_EX the line can read PASS or FAIL only if every one of the 20 excerpts is a non-null, non-void T-C trial of a C_TESTED programme;
a null excerpt, an excerpt of a C_NOT_TESTED programme or one void is enough to prevent it, which on TCX- and HQ-heavy music is likely. The best case by structure is in FC19 (20 of 20 in structures A and E only; B 13, C 6, D 0, H 9; F and G are
supplementary). The build prints n_best = the number of non-null excerpts of C_TESTED programmes before phase kit (B15), so that the owner knows before listening what the session line can read; the cost of this rule and the alternatives
are in the L1 row of Appendix E.

6.9 Order of operations (normative; the generator has no other order; each step uses only what the steps before it produced).
1. Verify the pins and the import closure (3), the constants and report.json hashes, session-manifest.json, the block manifests, the refusals (2.2); read listen-manifest.json; if section 17 holds an amendment of the
   values of 13.3, verify that its commit is an ancestor of HEAD and an ancestor of the commit that added listen-manifest.json (B16 parts a and d): no registered span is rendered before this check.
2. Pass 1, replay output only, no audio: eligible windows (6.2), gap_words and fill_slots (6.3), ranking and L_p (6.4), allocation
   (6.5) and the pool (6.6) for every programme of every valid frequency. Assign flo_index, 0-based: first the pass-1 chosen windows
   in the order (programme index, c0 ascending), then the pool windows in the order (programme index, rank). Print the allocation;
   stop if the total is below N_BUILD_MIN.
3. Render, which needs SEED and the pins but NOT the SALT: for every programme with a chosen or pool window, the span (7.1 step 2), the
   adapter directory, the solver, S, C, E and FLOOR(S) for every chosen and pool window; the cut clips, the null flags of 4.3, the
   LR1 gain of E, the near-silence and rail tests, and the solved counts. The UTC start time of each span render is appended to render_log (6.7).
4. Apply the replacements of 6.6 mechanically, programme by programme; recompute total (stop below N_BUILD_MIN: B18), thin and C_TESTED (6.8); assign the final
   excerpt ids e01..eNN by (programme index, c0 ascending).
5. Write the final selection.json (6.7) and compute its sha256. Write custody.json with that sha256, the spec sha256, HEAD and the sha256 of render_log, and
   stop (phase `select` ends). The commit of custody.json is a precondition of step 6 (build check B16 part c). selection.json is not
   committed and not sent to the owner.
6. Phase `kit`: SALT (9.3) from the spec sha256 and sha256(selection.json). Trial list (9.4), the trial-order file and its hash (9.6), clip numbers, fade, dither (a dither
   rail sample re-draws that clip with the next dither stream index r, logged: 9.5), WAV, zips.
7. key.json is written under `_internal` and sealed; custody.json gains sha256(key.json), order_sha256 and the sha256 of each kit zip; commit.
8. Sittings, answers committed, key released (after a VALID scoring only), scoring and publication: 9.6 and 9.7.

## 7. Render path

7.1 Per (block, frequency, programme) span (step 3 of 6.9):

1. Verify pins (section 3) and the replay `report.json` constants and output hashes.
2. Span: c_start = max(c_lo - 25, first counter of the block), c_stop = min(c_hi + 5, last counter of the block, 5 + the largest
   c0 + 7 over the chosen and pool windows of the programme); c_lo, c_hi as in 6.1. Counters are those of groups_<kHz>.csv (one row per
   counter on air; the recorder stops about 10 s before the block END (contract C-12, examples/dec03/capture/amend3/record_loop_grid.sh), so the last 10 to 12 groups of the block have no recording (10 with a guard of 8 s, 12 with a guard of 10 s),
   are S7 and are never selected, ANALYSIS-SPEC 1.4; a statement about the last window of a block uses the real recording end, not B1). c_origin = the first counter at or after c_start that has an admitted unit (4.1, origin rule). The span start rule is normative:
   every arm is decoded from c_origin, never from a later point (7.2), and every index below is counted from c_origin, not from c_start and not from a window start.
3. Build the adapter keyed directory (4.1). `scheduler.load_keyed` rebuilds `keyed_timeline` and must give a stream whose sha256
   equals the one the adapter recorded (build check B6).
4. Solver (4.2 item 2) on that directory.
5. S: `scheduler.schedule` with the solver outputs, then the wrapper (4.2 item 3): frames, keep, decision rows. C: keep_C = keep_S with
   every slot whose decision row is `fill` or `solved` cleared, same frames.
6. E: the call written out in the arms table of 4.2, on the in-time units of the transport, ticks = 3 * (c - c_origin) + p; each rendered file (`info['files']`, fields
   `file`, `first_native_tick`, `first_slot`) is read back and written into a span-length int16 array (zeros where no run exists) at sample offset
   (first_native_tick * 20 + first_slot) * 640, cut at the array end; tick 0 is phase 0 of counter c_origin (the offset formula of the FC5 prototype).
7. FLOOR(S): for each chosen and pool window w, keep_F = keep_S & (default_rng([20261205, 41, flo_index(w)]).random(n) >= 0.80) with n = the
   number of slots of the decoded span counted from c_origin, decoded from c_origin to the window end (c0 + 7).
8. Decode S and C with `EVS_dec -q -no_delay_cmp 32` called directly (3.3) over the whole span (one decode per arm per span), and one FLOOR(S)
   decode per chosen or pool window. Output length must equal slots * 640 samples.
9. Cut each excerpt: samples [(c0 - c_origin) * 38400, (c0 - c_origin + 8) * 38400) of each arm's span array.
10. Null flag of T-C by treatment (4.3). 11. Level rule LR1 (section 8) for E. 12. After the SALT exists: fade, dither, WAV (9.5).

7.2 Why full history. The decoder keeps state (concealment history, noise levels, bandwidth) that never washes out. On the dev
S (real v3 gate, dev0448, 8 random windows, FC12), windows decoded from a lead-in of 0, 1, 2, 5, 10, 25, 50, 100 and 200 groups differ from the
full-history decode in 8, 8, 8, 7, 7, 5, 5, 5 and 5 of 8 windows; at 200 groups the error energy is still -2.7 dB of the window's own
energy at the median (up to +0.3 dB at the worst window); the stage-1 reviewer's own eight windows differed at every lead up to 200. A
decode that starts at the span start and ends at the window end is bit-identical to the full-span decode inside the window (4 of 4
windows, FC12), so the cut is causal and reproducible; the span start rule of 7.1 step 2 (the start is c_origin, 4.1) is therefore normative (a different start
is a different audio). Decode cost is small: 15 ms per group for an arm (FC2).

7.3 Build checks (all asserted at build; any failure stops the build with a message and writes nothing for the owner; 7.5 says what a
failure after the freeze means):

| id | check |
|---|---|
| B1 | the replay statuses of the 8 groups of every excerpt, read again from groups_<kHz>.csv at the end of the build, equal those in selection.json |
| B2 | two complete runs of steps 1 to 5 of 6.9 (also with --jobs 1 and --jobs 2) give selection.json with the same sha256; two runs of steps 6 and 7 give kit zips with the same sha256 and the same order_sha256 |
| B3 | every clip: 307,200 samples, mono, 32,000 Hz, 16 bit, canonical 44-byte header, 614,444 bytes |
| B4 | every WAV has the same size and the same header bytes; mtime fixed to 2026-12-05T12:00:00Z |
| B5 | no clip that enters a trial contains -32768 or 32767 after dither. The clips covered: S, E after the LR1 gain, C (non-null T-C only), every FLOOR(S) (before the SALT, 6.6), REF, S_dev, FLOOR(R) (checked once, 5.1). A sample that reaches the rail through the dither alone is not a stop: the clip is re-drawn (9.5) |
| B6 | adapter: for every transport counter, accepted equals the csv accepted bit; held rows equal the admitted bits of the csv; the keyed stream rebuilt by the adapter hashes to the recorded value and starts at c_origin (4.1); the S decode has slots * 640 samples |
| B7 | S treatment counts per group: EXACT = 15 per S1 group, FILL + SOLVED only in S1 groups, no kept slot in S2 or S5 groups, no FILL and no role-2 or role-3 SOLVED slot in an M8LO group, for every excerpt; the rendered FILL count of every excerpt equals fill_slots of 6.3 |
| B8 | for every T-C trial: null == (keep_S == keep_C over the 480 slots); fill count 0 and solved count 0 imply null. The build never asserts sample identity |
| B9 | E on the excerpt with +-5 groups of context equals E cut from the span render, for 2 excerpts chosen by `rng_for('b9').permutation(N)[:2]` (this check runs after the SALT) |
| B10 | every trial kind count equals the formula of section 9.1 (N primary trials, the extra T-E trials of rule RE, 20 validity trials); the two sittings differ by at most one trial and each holds 10 validity trials |
| B11 | the key hash printed at the end equals the hash of the key file on disk; no file under a tracked directory is a wav or flac |
| B12 | the kit zip of a sitting holds only the clips of that sitting (two per trial, no key, no listing of arms, NO sheet: the sheet of Appendix A is a separate file), stored not compressed, with fixed timestamps; entry names equal the clip names of 9.5 |
| B13 | the wrapper (4.2 item 3, the module of 3.5): on a group set without M8LO groups it changes no slot; in an M8LO group every role-1 FILL, role-2 SOLVED and role-3 SOLVED slot of the pinned scheduler's output is concealed; random bytes planted in ks[11..15] of M8LO groups of the real span give identical slot decisions to zeros (the slots of the perturbed and the unperturbed run are equal, FC18); if a pinned scheduler is ever re-pinned with the gate built in, the wrapper changes no slot |
| B14 | solver provenance and closure: the model sha256 and every pin of 3.2 and 3.5 and the interpreter versions of 3.3 are recomputed and equal; the hidden-solver report's keyed_stream_sha256 equals the adapter's; the set of repo files loaded by the generator and by each solver process is a subset of the pin list (3.5) |
| B15 | inputs: constants of 2.2 equal (LAMBDA_MS included); refused frequency-blocks (valid_false, partial) listed, with n of m blocks measured per frequency; legacy_choice and missing_column_mixed_rx refused; counters and margins cast as in 2.4; block manifests tracked and unchanged; session-manifest.json committed and its block hashes equal; every sha256 of report.json equals that of the file read; at the end of phase select N_C_MIN equals the table of 6 and the build prints n_best (6.8: the non-null excerpts of the C_TESTED programmes) and, when n_best < N_C_MIN, the line `conceal-only half under-sampled: n_best informative of N_C_MIN (best case, before any answer)`, without stopping the build |
| B16 | amendment and custody order, three parts: (a) at the start of phase `select`, before any registered span is rendered, section 17 holds at most one amendment of the values of 13.3 and, if it holds one, its commit is an ancestor of HEAD; (b) at the end of `select`, the earliest start time in render_log is later than the committer time of that amendment commit, so no registered render precedes it; (c) phase `kit` starts only if HEAD contains a commit of custody.json holding the sha256 of the selection.json found in the work directory (6.9 step 5) and `git merge-base --is-ancestor <amendment commit> <custody.json commit>` is true; (d) listen-manifest.json (2.3) is first committed after the amendment: `git merge-base --is-ancestor <amendment commit> <listen-manifest.json commit>` is true, so the gate values were fixed before the blocks and the number of registered excerpts were known (stage-1d decision D3-9), and the commit of the pilot answers file (results/listen-pilot/answers-pilot.csv) is an ancestor of the amendment commit. The <amendment commit> is the oldest commit on the first-parent history of HEAD in whose diff of this file a line starts with the words of the paragraph of section 17 (`git log --first-parent --reverse -G'^Amendment 1 of section 17, dated' -- examples/dec05/m1-capture/LISTEN-SESSION-SPEC.md`), the <listen-manifest.json commit> the one that added it (`git log --first-parent --diff-filter=A --format=%H -- examples/dec05/m1-capture/results/listen/listen-manifest.json`); where section 17 holds no such paragraph, parts (a), (b) and (d) are vacuous and the generator prints "no amendment: the values of 13.3 stand" |
| B17 | sealed trial order: the trial-order file (9.6) is written in phase `kit`; order_sha256 = the sha256 of its bytes (ASCII, sorted keys, LF) is in custody.json, committed before the first sitting; the scorer recomputes it from key.json and the two are equal; the file names no arm |
| B18 | N_BUILD_MIN after the replacements (6.6): the total after the last replacement is at least 10, else NOT_MEASURED and no session; tested in pass 1 and again at step 4 of 6.9 |

7.4 Cost, disk and total build budget (FC2, FC4, FC14; development span of 579 groups, 502 live groups, `nice -n 10`, one BLAS thread, 4 cores
shared with another job). Stock decode 15 ms per group per arm; estimator 31 ms per group; scheduler 0.2 s per span; solver chain
(`hidden_listen_v2.py`) 199.3 s wall for the span, of which LSF 162.9 s, gain 25.5 s, pitch 0.5 s and the stream/decode tail
9.9 s: 0.376 s per live group for the solver stages alone, 0.344 s per span group in all (`solver-timing.json`). The solver cost depends on the ACELP density of the span,
because the LSF search runs once per ACELP role to solve: on an ACELP-rich slice of 77 groups (65 live) the LSF stage alone took 77.0 s, 1.185 s per live group, 3.8 times
the 0.313 s per live group of the LSF stage in a second run of the 579-group span (157.1 s against 162.9 s in the first; `solver-timing-acelp-slice.json`; the pitch stage of that slice failed with an IndexError, FC14), so
the solver time is a range, about 0.4 to 1.2 s per live group. Per programme span of G groups the build costs about G * (c_s * f_live + 2 * 0.015 + 0.031) + 0.015 * sum over its
chosen and pool windows of (c0 + 8 - c_origin) seconds, c_s between 0.376 and 1.2 s per live group and f_live <= 1 the share of live groups; with at most 44 windows (20 chosen,
up to 24 pool) the bound is (c_s + 0.061) * G_total + 0.66 * G_max seconds on one core. Six programmes of 30 minutes (G_total about 9000 groups, G_max 1500): about 4900 s (1.4 h)
at c_s = 0.376 and 12,300 s (3.4 h) at c_s = 1.2; six of 60 minutes (18,000 and 3000): about 9800 s (2.7 h) and 24,700 s (6.9 h); `--jobs 2` roughly halves each; the solver is
86 to 95 percent of the cost. Music made of TCX and HQ words has few ACELP roles to solve, so the low end is the likely one on registered music; the upper end is the budget. The
generator prints the estimate before step 3 of 6.9 and never shortens a span or skips an arm to fit it. Stage 1 quoted the stock decoder only.

Disk and schedule (contract C-11) [PENDING DECISION X7: owner]. The generator holds the arrays of one span at a time as memory-mapped temporary files under the work directory,
deletes them after the excerpts are cut, keeps only clips (at most 2 x 52 = 104 kit clips of 614,444 bytes, 64 MB, and 48 pilot clips, 29 MB) and refuses to start with less than 15 GB
free on the work volume. The machine has 47 GB free where the plan assumed 52 GB; the analysis driver refuses to start with less than 6 GB free on its OUT directory (ANALYSIS-SPEC
6.4); the owner schedule is to pack night 1 before the night-2 analysis and to run the listening generator only after the analysis of the blocks it reads is complete.

7.5 When a build check fails. A failing check stops the build; nothing is written for the owner. Before any answer exists the
generator or this spec may be changed to remove the cause only through a numbered amendment (section 17) committed together with the
failing check's output and its id; no check is ever relaxed, disabled, skipped or reworded without one, and a changed spec has a new
sha256 and hence a new SALT. After an answer exists nothing is rebuilt (9.6). A check that fails only on registered data is
therefore an event the owner can see in the repository, never a silent edit.

## 8. Loudness and level matching

LR0. No loudness normalisation to a target, no peak normalisation, no per-clip gain, anywhere, except LR1. Every clip
keeps the level the decoder produced. (The GAPONLY `normalise` is for its own source files and is not used.)

LR1. Arm E only, one gain per excerpt. L12: confirm the default: match (a) or none (b); cost: (a) is one processing step on
one arm that the listener cannot see, and it makes S lose more often (stricter for S); (b) leaves E about 11 dB quieter in 92 % of dev windows, so a
loudness-biased listener passes the shipped policy by default and the E half becomes easy. Active frames = the 20 ms frames of the S
clip (cut, before fade) whose energy (sum of squares of the 640 samples) exceeds 640 * (32768 * 10^(ACTIVE_DBFS/20))^2, ACTIVE_DBFS = -60.
L_S and L_E are 10 log10 of the mean square over the samples of those frames in S and in E. g = 10^((L_S - L_E) / 20), clipped to
[0.125, 8.0]; if S has no active frame g = 1; if max |g * E| > 32000 the gain is 32000 / max |E|. E' = rint(g * E), int16, then fade
and dither. The applied g, L_S and L_E go into the key and the scorer output. Reason: the estimator is quiet by construction (dev
median E-S -11.46 dB, 92 % of windows beyond 3 dB, FC5), and an unmatched, quieter clip loses a "which is better" judgement for
loudness alone, which would make the estimator half too easy to pass. After the gain the E-S window difference is +0.41 dB at the
median (p10 0.00, p90 1.97); the gain median is 3.88 (11.8 dB), range 0.95 to 4.20; the clamp and the peak cap were counted, not assumed, and never bound (FC5, regenerated
at stage 1c with the rule as written here; the figures of stage 1b, 3.86, 0.95 to 4.23, +0.47 and 1.66, came from taking L_E over E's own active frames, which is not this rule).
S itself is never scaled.

LR2. S, C, REF, S_dev, FLOOR: no matching. S and C come from one decoder and one gain; on the dev span with the real gate their window
levels differ by -0.02 dB on average and 0.81 dB at most (FC5). A null pair is two copies of S. The floors are deliberately lower
in level (section 5).

LR3. Listener side (sheet): set the volume once for the whole sitting and do not touch it; same playback chain for both
sittings; no equaliser. Recorded in the answer notes (section 10).

8.1 LSD and the level reference (the one spectral measure of this spec; it describes the floors and the panel in 5.2, FC9 and FC13 and the Q_S fallback of 13.3, and enters no verdict). For two
int16 arrays x (tested) and r (reference) of equal length, cut to nF = len(r) // 640 whole frames of 640 samples (20 ms at 32 kHz, no overlap): per frame, with w = np.hanning(640) in float32
and the frames converted to float32, PX = |rfft(x_frame * w)| and PR = |rfft(r_frame * w)|, bin k at the frequency 50 k Hz (rfftfreq(640, 1/32000)); D = 20 log10(PX + 1) - 20 log10(PR + 1)
per bin; only the bins with 50 <= f < 8000 Hz (k = 1 to 159) are used; a frame is active iff the energy of the REFERENCE frame, the sum of its 640 squared int16 samples, exceeds
640 * (32768 * 10^(ACTIVE_DBFS / 20))^2 with ACTIVE_DBFS = -60 (the active-frame test of LR1); LSD = the mean over the active frames of sqrt(mean over the used bins of D^2), in dB, and no
value if no frame is active. The samples are the int16 values, never rescaled, and 32768 is the reference of every dBFS in this document (6, 5.2). The reference implementation is the function `lsd`
of the prototype `panel.py` (text in `sources.json`), whose outputs are the LSD values quoted here (FC9, FC13).

## 9. Trial list, seeds, balancing, sittings, blinding, key

9.1 Trials. N = number of final excerpts (20 for condition 2; 10 to 19 supplementary). Every excerpt has exactly one PRIMARY test trial: T-C (S vs C) if its programme is C_TESTED
(6.8), T-E (S vs E) otherwise. Extra T-E trials bring the estimator half to about 10 trials (rule RE; applied here, and written into the plan by the numbered amendment drafted in
Appendix F: L2). E_TARGET = 10, RE_MIN = 2; n_sub = the number of excerpts of C_NOT_TESTED programmes (their primary trial is already a T-E). (1) Every C_TESTED programme contributes the
excerpts of its first min(RE_MIN, a_p) ranks, in rank order (each gets an extra T-E in addition to its T-C). (2) While n_sub + the number of extras so far is below E_TARGET and some excerpt of a
C_TESTED programme has no extra T-E, one more is added in round-robin over the C_TESTED programmes (programme index order, next rank first). An excerpt therefore has at most one trial per
alternative, so no excerpt is counted twice in 11.3 (X6), and the two test trials of an excerpt (T-C and extra T-E) are never in the same sitting (9.4 step 2). Validity trials, fixed numbers: VF-S 4
(S vs FLOOR(S)), VI 6 (S vs a second copy of S), VF-R 4 (REF vs FLOOR(R)), VR 6 (REF vs S_dev). Number of trials T = N + n_x + 20, n_x = the number of extra T-E trials: at N = 20, T = 40 when no
programme is C_TESTED (n_x = 0, every excerpt has a T-E) and up to 52 when six C_TESTED programmes of 3 to 4 excerpts give n_x = 12; three C_TESTED programmes of 7, 7 and 6 excerpts give 50 (the E
half then has 10 trials, 4, 3 and 3 per programme). Two sittings of T / 2 trials, differing by at most one (20 to 26 at N = 20; about 25 s per trial, two clips of 9.6 s plus the decision, so about 8 to
11 minutes per sitting). Null T-C trials stay in the list (they are the designed identical pairs of the C half). There is no T-G (arm G is closed) and no T-E2: the second E trial of the stage-1b
structure is retired, which also makes the aggregation per excerpt exact. The literal structure of the plan (every excerpt twice, 2 N + 20 = 60 trials) is the alternative of L2, described in Appendix F.

9.2 Trial record fields (key): trial id (`s<sitting>_<position:02d>`, position 1-based in the sitting), sitting, position, kind, excerpt id
or panel id, programme index (-1 for the panel), arm of clip 1 and of clip 2, `ref_first` (clip 1 is the a-arm), `null` (T-C only, 4.3), E
gain, L_S, L_E, clip serials, dither stream indices r used (`dither_redraws`). The a-arm of each kind is: T-C S, T-E S, VF-S S,
VF-R REF, VR REF, VI the first of two identical copies; a null T-C trial: S, the first of two identical copies.

9.3 Seeds and salt.
- SEED = 20261205 (clip-level streams: dither, FLOOR draws).
- SALT = first 32 hex characters of sha256 of the ASCII string "M1-LISTEN-V1|" + spec_sha256 + "|" + selection_sha256 + "|" + attempt, where spec_sha256 is
  the sha256 of this file as committed (the generator reads the blob at HEAD and refuses if the working-tree file differs),
  selection_sha256 the sha256 of the FINAL selection.json (6.9 step 5), attempt = "1" for the first build and "2" for the one follow-up allowed by 9.7. Nothing in it is chosen
  by a person at build time.
- `rng_for(purpose)` = `numpy.random.default_rng(int.from_bytes(hashlib.sha256((SALT + "|" + purpose).encode("ascii")).digest()[:8],
  "little"))`; purposes: `validity`, `sitting`, `position`, `order`, `b9`. Every call below is a method of the generator named, called in
  the order written.
- dither of clip serial k, draw r: `numpy.random.default_rng([SEED, 31, k, r])`, r = 0 for the first draw, k = 2 * (T_before + position - 1) + (0 for
  clip 1, 1 for clip 2), T_before = 0 for sitting 1 and the number of trials of sitting 1 for sitting 2.
- FLOOR(S): `default_rng([SEED, 41, flo_index])` (section 4 arms table, 6.9 step 2); FLOOR(R): `default_rng([SEED, 42, panel_index])`; pilot floors: tags 43 and 44 (13.3).
  All indices are 0-based unless a trial id or position is named (1-based).

9.4 Construction. Rows are created in a fixed order: for each excerpt in id order its primary trial and then, if it has one, its extra T-E; then VF-S in the order of perm[:4]; VI in the order of
perm[4:10]; VF-R in the order of pp[:4]; VR in the order of pp[4:10]. The excerpt index is the 0-based place in id order. Kind names are sorted as ASCII strings (T-C < T-E < VF-R < VF-S < VI < VR).
1. `validity`: g = rng_for('validity'); perm = g.permutation(N): VF-S excerpts = perm[:4], VI excerpts = perm[4:10] (disjoint; N >= 10 guaranteed
   by N_BUILD_MIN, tested after the last replacement, B18); then pp = g.permutation(10) (second call on the same generator): VF-R = panel windows pp[:4], VR = pp[4:10] (indices of 5.1; of 5.3 in attempt 2).
2. `sitting`: g = rng_for('sitting'); r = g.random(N); b = int(g.integers(0, 2)) (in this order). Sort the excerpts by (programme index, r[i]) and walk them in that order with two counters m = u = 0:
   an excerpt with an extra T-E sends its T-C to sitting 1 if (b + m) is even, else to sitting 2, and its extra T-E to the other sitting, then m = m + 1; any other excerpt sends its primary trial to
   sitting 1 if (b + u) is even, else to sitting 2, then u = u + 1. So the two test trials of an excerpt are never in the same sitting, and each counter alternates the sittings. The j-th row (0-based,
   creation order) of each validity kind goes to sitting 1 + (j mod 2): each sitting holds 10 validity trials and the sittings differ by at most one trial in all.
3. `position`: g = rng_for('position'); strata sorted by key = (kind, programme index) for T-C and T-E and (kind, -1) for VF-S, VI, VF-R, VR. For each stratum in sorted order, items in creation
   order: od = g.permutation(len(items)); s = int(g.integers(0, 2)); the item items[od[k]] gets ref_first = bool((s + k) % 2), k = 0, 1, ...; ref_first true means the a-arm plays first. Each stratum
   is balanced to within one and the validity kinds exactly.
4. `order`: g = rng_for('order'); for sitting 1 and then sitting 2 (one generator): T = the rows of the sitting in creation order; repeat seq = [T[i] for i in
   g.permutation(len(T))] and accept the first seq with: no two consecutive test trials (T-C, T-E) from the same programme; no three consecutive
   trials of the same kind; no run of more than 6 consecutive test trials (so validity trials are spread). At most 200,000 attempts per sitting; if none is
   found the build stops (7.5); the constraints are never relaxed. Trial ids are assigned in the accepted order.

9.5 Clips. Cut (7.1 step 9), E gain (LR1), then fade, dither, WAV (after the SALT exists):
- fade: raised cosine over 640 samples (20 ms) at both ends, r = `sin(0.5 * pi * (arange(640) + 0.5) / 640) ** 2`, y[:640] *= r, y[-640:] *= r[::-1], on every
  clip including REF;
- dither: TPDF, g = default_rng([SEED, 31, k, r]), `d = g.random(n) - g.random(n)` (two successive calls, n = 307,200), y' = `rint(y + d)` clipped to int16.
  Every clip has its own stream, so the two copies of an identical pair differ in the last bits (max 2 LSB in FC10) and no payload equals any arm
  array. If y' contains -32768 or 32767 the clip is re-drawn with the next dither stream index r + 1 (up to r = 9; a clip that still has a rail sample at r = 9
  stops the build); the clip serial k and the final r are logged in the key (`dither_redraws`). The re-draw touches only that clip's dither, never the
  selection or the trial list;
- WAV: `wave` module, mono, 32,000 Hz, 16 bit, 44-byte header, mtime 2026-12-05T12:00:00Z;
- names: `<trial id>_1.wav` (plays first) and `<trial id>_2.wav`, trial id = `s<sitting>_<position:02d>` (position = place in the seeded order). Nothing in a
  name, a header, an mtime or a zip entry depends on arm, excerpt, programme or kind;
- kit: one zip per sitting, ZIP_STORED, fixed timestamps (1980-01-01), entries sorted by name, the clips only; the owner sheet (Appendix A) is a separate
  text file outside the zip (B12).

9.6 Blinding and custody timeline.
1. Freeze commit: this spec, the generator, the scorer, the pins. If the pilot of 13.3 is run, Amendment 1 follows it, after the freeze commit, before the commit of listen-manifest.json (step 2) and before any registered render
   (step 3): B16 parts a, b and d.
2. Replay of the registered blocks (ANALYSIS-SPEC); session-manifest.json and `results/listen/listen-manifest.json` committed, the latter after Amendment 1 where there is one (B16 part d). No audio exists yet.
3. Phase `select` (6.9 steps 1 to 5). Commit `results/listen/custody.json` holding sha256(selection.json), the spec sha256, HEAD and the sha256 of render_log. selection.json is NOT
   committed and not sent. NO hash of any arm array, G.192 stream or span decode is committed before the last sitting is saved (a hash of an arm array would
   unblind a clip by hashing: this is exactly what the first GAPONLY kit commit exposed, per the comment on WAV_POLARITY in `gaponly_listen.py` (committed at
   b1d70fae) and the commit 4fc06b78 it names; here the per-clip dither makes payloads unique and the rule keeps those hashes out of git until after scoring).
4. Phase `kit` (6.9 steps 6 and 7). The key, the trial-order file and the per-arm arrays stay under `work/listen-m1/<session>/_internal/` (untracked, never sent to the owner). The trial-order file
   `trial-order.json` is the list of rows (trial id, sitting, position, kind, excerpt_or_panel_id, ref_first) in the order of the trial ids, ASCII, sorted keys, LF; order_sha256 is its sha256, the
   sealed trial order: generated by script, fixed by hash before any sitting, and, being part of the key content, checked again by sha256(key.json). Commit sha256(key.json), order_sha256 and the
   sha256 of each kit zip, added to custody.json, BEFORE the first sitting (B17).
5. Send the kit to the owner as files (no repository copy). No wav or flac under a tracked directory (B11).
6. Sittings. Two, separated by at least 1 hour (a day is better); each in one go, volume fixed. The first answer of each trial is final.
7. The owner saves `answers-<session>.csv` and commits it BEFORE opening the key. Only then is the key released to the scorer. The scorer checks sha256(key.json), order_sha256 and sha256(selection.json)
   against custody.json.
8. Scorer output and answers are committed together with custody. If the status is VALID, key.json and selection.json are published in the same commit; after a DISCARD or an INCOMPLETE session they are
   withheld under `_internal/` (9.7).
9. No rebuild after an answer exists. If a build is found broken before any answer, it is rebuilt from the same inputs (the SALT changes only if the spec or the
   selection changed) and the reason is written to custody.json under `rebuilds`, through the amendment rule of 7.5 if the spec changes. A second session
   (attempt 2, new SALT and new excerpts) is allowed only under 9.7 and 11.8.

9.7 Custody of the key (withheld after a DISCARD or an INCOMPLETE session, published after a VALID scoring whatever its verdict) and the follow-up (L11). key.json and selection.json name the arm of every clip and every window. A listener who has seen them can recognise which clip is E or
FLOOR in any later session on the same clips, so a repeat on identical excerpts measures memory and not hearing, and is not allowed.
1. VALID session (a PASS or a FAIL verdict stands): key.json and selection.json are published with the scorer output (9.6 step 8).
2. DISCARD or INCOMPLETE: key.json and selection.json of that attempt are NOT published; they stay under `_internal/`, their hashes stay in custody.json, and the scorer output committed for it prints the
   gate results, the voids and the counts per kind only, no trial-level arm. They are published after the follow-up has been scored, or, if none is run, when the owner closes the listening record of the
   capture by a commit that says so.
3. Follow-up: at most one in all, whatever the first outcome: a new full session after a FAIL, or the repeat after a DISCARD for voids or structure or after an INCOMPLETE session, or, only by an
   explicit owner decision, a new session after a DISCARD for a failed validity gate (G1, G2 or G3). Its reason is written to custody.json (`follow_up_reason`, with the owner's decision where one is
   required) and committed BEFORE the follow-up's phase `select` starts; the generator refuses an attempt 2 without it and always refuses an attempt 3 (UT24).
4. Attempt 2 uses a new SALT (attempt = "2", 9.3) and NEW EXCERPTS: the generator excludes every window of attempt 1 (chosen or pool) and every window that starts within MIN_SEP groups of a chosen window
   of attempt 1, reading them from the selection.json of attempt 1 (published after a VALID session; after a DISCARD or an INCOMPLETE session read from `_internal/` by the generator only, never shown); a
   shortfall of excerpts follows the shortfall rule of 6.5, and a follow-up with fewer than 20 excerpts is SUPPLEMENTARY. Attempt 2 also uses the validity panel of 5.3, disjoint from the panel of 5.1 (stage-1d decision D3-9; FLOOR(R) seed tag 45), and its
   validity lines carry the label "memory-assisted: 1 of 10 panel windows were heard in the pilot" (`panel_fresh` = 9); no window of the panel of 5.1 is used again.
5. A follow-up is not independent evidence about the first session: the listener remembers the first and, after a FAIL, has seen its listed preferences. It is reported as a descriptive second session
   beside the first (11.8), never combined with it and never replacing it.

## 10. Answers CSV

One file, `results/listen/answers-<session>.csv`, UTF-8, LF, header exactly
`trial,sitting,answer,saved_utc,note`, one row per trial in any order, written by the owner (Appendix A tells how).

| column | rule |
|---|---|
| trial | one of the key's trial ids, exactly once |
| sitting | 1 or 2, equal to the key's sitting for that trial |
| answer | exactly one of `first`, `second`, `tie`, `void` (lower case) |
| saved_utc | ISO 8601 UTC or empty |
| note | free text (csv quoting allowed); by convention the first row of each sitting names the playback chain and states whether the volume was fixed; REQUIRED and non-empty on every `void` row, naming the reason |

`first` = the clip that plays first is better, `second` likewise, `tie` = cannot tell or equally good, `void` = the trial
could not be judged (interruption, wrong file, playback fault). Not allowed: missing or extra trials, duplicates,
other values, a `void` row with an empty note, answers for a sitting that was not played (reported INCOMPLETE).

## 11. Scorer

`listen_session.py score --key KEY --answers CSV --out DIR`. Deterministic, no random numbers, scipy only for
exact binomial limits.

11.1 Structure. sha256(key.json), order_sha256 (recomputed from the key) and sha256(selection.json) equal custody.json; trial ids of the CSV equal the key's; every answer legal; every void has a
note; sittings match. Else status INCOMPLETE (no verdict). Voids: more than 3 in all -> status DISCARD (too many unjudged trials). The void count per
trial kind is printed.

11.2 Mapping and validity gates. For each trial, the answer and `ref_first` give the preferred side: `a` (S, REF, or the first copy for VI and null T-C), `b`,
`tie` or `void`. Gate values (every threshold fixed here; set from ASSUMED listener models, not from data, and changeable once by Amendment 1, 13.3):

| gate | definition | value |
|---|---|---|
| G1 floor rejected | over VF-S and VF-R (8 trials): n1 = non-void trials, c1 = trials answered `a`; a tie on a floor trial is not a rejection | pass iff c1 >= n1 - 1 AND the count of `a` in VF-S >= min(3, non-void VF-S) AND the count of `a` in VF-R >= min(3, non-void VF-R) |
| G2 reference not beaten (a sanity line) | over VR (6 trials) | pass iff count of `a` (REF) >= 4 AND count of `b` (S_dev) <= 1 |
| G3 identical pairs are ties | the SIX DESIGNED identical pairs VI only: n_id = non-void VI trials, pref = answers `a` or `b` | pass iff pref <= G3_MAX = 1 |
| void limit | all trials | at most 3 voids, each with a note |

Null T-C trials are NOT part of G3: they are printed beside it (n_null non-void, pref_null) and enter the calibration of 11.5 as a second
estimate of the identical-pair noise. Any gate failed -> status DISCARD, "too coarse", with the gate results printed. Nothing else is
computed or printed as a verdict.

G1 and G3 relax the literal reading of protocol section 2 and plan section 8 (every floor trial rejected, every identical pair a tie) (X5). The literal reading is: all 8 floor
trials answered `a` and no designed identical pair preferred (G3_MAX = 0). Its cost, computed (`gate-exact.json`): the assumed honest listener would pass G1 with 0.784 instead of 0.978 and G3 with 0.606
instead of 0.923, so G1 times G3 falls from 0.902 to 0.475 (about 0.47: eight rejections at 0.97 each, six identical pairs without one preference at 0.92 each), and all gates together from 0.842 to
0.443; the lazy-honest listener from 0.269 to 0.108. The tolerances are the applied option; Mythos agreed to one preferred pair of six for G3 and called the 7-of-8 floor gate the gate that does the
work (reply Q4). G2 was (REF >= 3, S_dev <= 1 of 6) in the stage-1 text, loosened there from (4, 0). The clause `a >= 3` alone is passed by a coin-flipper 0.656 of the time (Mythos: about 65 percent by pure guessing); with `b <= 1` as
written the gate already passed that listener 0.109, and it still does with `a >= 4`, because the clause `b <= 1` binds. Raised to (4, 1) it costs the assumed honest listener 0.964 to 0.933 and the
lazy-honest listener 0.645 to 0.341, and brings a three-way random listener from 0.189 to 0.080 (variants `a >= 3, 4, 5` in `gate-exact.json`). G2 is a sanity line: the floor gate G1 (7 of 8; a coin-flipper
without ties passes it 0.035) is what carries the validity, and G2 is not read as evidence of how S compares with S_dev.

Assumed listener models (not measured; the gates were tuned on them in stage 1, and are re-evaluated here for the final G2 and G3; exact sums in `gate-exact.json`; the last column is the literal reading
of X5, with G2 as written):

| model | floor trial (a, tie, b) | VR trial (a, tie, b) | identical pair preferred | pass G1 | pass G2 | pass G3 | pass all | pass all, literal reading |
|---|---|---|---|---|---|---|---|---|
| honest | .97 .02 .01 | .85 .10 .05 | 0.08 | 0.978 | 0.933 | 0.923 | 0.842 | 0.443 |
| lazy-honest | .90 .08 .02 | .50 .45 .05 | 0.05 | 0.813 | 0.341 | 0.967 | 0.269 | 0.108 |
| sloppy | .85 .10 .05 | .60 .30 .10 | 0.25 | 0.657 | 0.525 | 0.534 | 0.184 | 0.025 |
| always tie | 0 1 0 | 0 1 0 | 0 | 0 | 0 | 1.000 | 0 | 0 |
| random | 1/3 each | 1/3 each | 2/3 | 0.003 | 0.080 | 0.018 | 0.000 | 0.000 |
| always first | .5 0 .5 | .5 0 .5 | 1 | 0.035 | 0.109 | 0 | 0 | 0 |

At stage 1 the honest listener passed all gates with 0.934 (G3 rule: a third of a pool of identical pairs, here floor(6/3) = 2; G2 as (3, 1)); the fixed G3 limit costs about 0.065 of honest passes and G2
(4, 1) about 0.03 more, and they buy gates that no longer loosen with the supply of registered data (stage 1: G3 from 2 of 6 up to about 8 of 26) and a reference line that a guesser does not pass. A third of
identical pairs was also far looser than the aggregation rule tolerates: at noise 1/3 the rule false-fails 0.37 per programme and alternative at n = 7 (FC8). The gate values are statements about assumed
listeners, not evidence.

11.3 Per programme and alternative (status VALID only). The unit is the excerpt (D9). For programme p and X in {C, E}: an excerpt counts for X when it has a trial of X that is neither null nor void; by 9.1 it
has at most one, an excerpt never having two trials of the same alternative, so counting excerpts is counting trials. n = n_ship + n_alt + n_tie, with n_ship = excerpts answered `a` (shipped preferred), n_alt = excerpts answered `b` (alternative preferred) and n_tie = ties (the counts are not written a and b, which
are the answer letters). Verdict:
- FAIL iff n_alt - n_ship >= TOL, TOL = 1 (that is n_alt > n_ship, the agreed rule): the alternative of L7 is TOL = 2 (n_alt >= n_ship + 2); at n = 7 and noise 0.10 the false-fail rate per programme and alternative is 0.229 (TOL 1)
  against 0.035 (TOL 2), and over the six halves of three C_TESTED programmes (C 7, 7, 6 and E 4, 3, 3) the session false-fails 0.70 against 0.12, at the price of power against a strong true preference 0.95
  against 0.86 at n = 7 (0.87 against 0.62 at n = 4) and against a weak one 0.72 against 0.48 (0.60 against 0.28 at n = 4) (FC8); the recommendation applied is the agreed text;
- PASS otherwise (including n_alt = n_ship, including all ties);
- NOT_TESTABLE_IDENTICAL if every T-C trial of p is null (C only; by 6.8 a C_TESTED programme has at least 3 non-null T-C trials, so this is a guard);
- C_NOT_TESTED if p has no T-C trials (6.8; C only);
- NOT_MEASURED if the trials exist and every one is void or null.
programme_verdict: FAIL if either half is FAIL; PASS if no half is FAIL and at least one half is PASS; NOT_MEASURED otherwise. Thin programmes (a_p < 3) use the same
rule and are flagged, never exempted. Frequencies and blocks are separate programmes. The E half of a programme has 1 to a_p trials under rule RE (9.1), so its verdict rests on few excerpts: FC8 gives the
false-fail and the power for n = 1 to 4 and the session-level false-fail of the structures of 9.1, and the counts per programme and half are printed (12). Under the literal structure of Appendix F an excerpt can
have two E trials; the unit is then still the excerpt: alternative preferred when both are `b`, shipped preferred when both are `a`, otherwise a tie, and a split pair is listed.

11.4 Listing. Every answer `b` of a non-null T-C or T-E trial, whatever the verdict of its programme, is printed as a row: trial id, sitting, position, excerpt id,
block, frequency, programme start_utc, alternative, counters (c0 .. c0 + 7), the 8 status letters, gap_words, fill_slots, solved_slots, fill_m8lo, m8lo_removed_fill, m8lo_removed_solved, padded_groups, mixed_receiver, and for E the applied
gain and L_S, L_E. Ties are not listed (they never fail); their number is in the per-programme counts.

11.5 Calibration (informative, never a gate). From the VI trials: r_hat = pref / n_id with the exact one-sided 95 % upper limit; from the null T-C trials the same ratio is
printed as a second estimate. For each programme and alternative: n informative trials and P_noise_fail = P(n_alt - n_ship >= TOL) when each trial is preferred to the
alternative with probability r_hat / 2 and to the shipped with probability r_hat / 2 (exact multinomial sum). It shows how much of a FAIL a listener with that
identical-pair noise would produce alone (FC8: at r = 0.10 it is 0.16 per programme and alternative for an E half of n = 4 and 0.23 for n = 7, and 0.70 over the six halves of three C_TESTED programmes).

11.6 Session line. Three-valued, never a bare PASS. `CONDITION2_LISTEN` = NOT_MEASURED if status is not VALID, or total excerpts < N_EX (the session is then
SUPPLEMENTARY), or no programme has a verdict other than NOT_MEASURED, or n_info < N_C_MIN (6.8: n_info = the informative conceal-only excerpts of the C_TESTED programmes, T-C trials that are neither null nor void);
in the last case the value reads `NOT_MEASURED (conceal-only half under-sampled: n informative of N_C_MIN)` and the verdicts of the E half, then those of the C half, FAIL included, are printed beside it (L1: the line declines to call
the condition measured, it does not hide a FAIL); FAIL if any programme verdict is FAIL; PASS otherwise. An excerpt in which S and C are identical is printed as `null by construction` (4.3), counted per programme and in all. It is printed
with these fields on the same line group and in listen-result.json, never alone:
- the listener statement, fixed text: "single listener, aware of the policy, the arms and the hypotheses; not a blind test" (0.1, 12);
- programmes listened k of K (k = programmes with a verdict other than NOT_MEASURED; K from the labels files, 6.5 step 7);
- halves per programme and in count: BOTH (the C half and the E half each have a PASS or FAIL verdict), E_ONLY (the C half is C_NOT_TESTED, NOT_TESTABLE_IDENTICAL or
  NOT_MEASURED and the E half has a verdict), NEITHER; the counts b, e, n of the programmes listened, the number of C_TESTED programmes, the total of informative C trials and
  the number of excerpts of each half of each programme (11.3: the E half has 1 to a_p of them under rule RE), n_info of N_C_MIN and the number of excerpts that are null by construction;
- label families listened or present-but-not-listened (TCX-heavy, HQ-heavy, mixed);
- total excerpts against the 20 required, and the SUPPLEMENTARY flag;
- the unused programmes with reasons (`no_selectable_window`, `beyond_P_MAX`, `frequency_invalid`), the refused frequency-blocks with their reasons, per frequency the n of m blocks measured, thin programmes;
- voids by kind, r_hat with its upper limit, and over the excerpts the totals of fill_m8lo, m8lo_removed_fill, m8lo_removed_solved (by role), padded_groups, mixed_receiver, other_e8_f7 and the
  counts S1_m8hi, S1_idle, S1_m8lo;
- per frequency, in the same line as every figure that belongs to music (A4): the label "N of M music windows qualified", N and M the sums of `music_qualified` {n, m} over the measured blocks of
  listen-manifest.json (6.1);
- per (block, frequency): the mixed-receiver groups among ALL complete groups, `mixed_receiver_all` {mixed_receiver, complete_in} (2.4), beside the excerpt total of mixed_receiver; and `listen.n3_solved_sample`, n solved of n eligible slots over
  the excerpt windows (6.7), labelled a sample and outside every coverage sum; for attempt 2 also `panel_fresh` and the label of 5.3 beside G1 to G3;
- per frequency, beside the frequency: `rr_result` and `rr_sentence` of `role1_truth_<kHz>.json` when the file exists (4.2 item 5), else the words "ROLE1 read-out: file not present".
The scorer never writes a sentence about quality of its own: the sentences it prints are the fixed texts of this list and the `rr_sentence` copied from the ROLE1 file. The wording of a PASS in a
report is section 12.

11.7 Output: `listen-result.json` (Appendix C) and a printed table. Same input, same bytes.

11.8 Disposition (replaces the stage-1 sentence that a fail is "listened to again"; custody and the follow-up are 9.7, L11).
1. A FAIL stands for that session. It is never reinterpreted as an alarm, no listed `b` is re-auditioned to confirm or overturn a verdict, and nothing is
   re-run after the answers exist.
2. At most one follow-up in all (9.7 item 3): a NEW FULL session after a FAIL (attempt 2: new SALT, NEW excerpts, the validity panel of 5.3, same frozen rules; a second listener if the owner agrees, 0.1), reported BESIDE the first
   and never replacing it; the report prints both. A follow-up cannot change the first session's CONDITION2_LISTEN. Its reason is written down before it is run (`follow_up_reason` in custody.json,
   committed before its phase `select`).
3. After a DISCARD for voids or structure, or an INCOMPLETE session, one repeat is allowed (attempt 2, new SALT, new excerpts and the panel of 5.3, since key and selection of attempt 1 are withheld, 9.7); the DISCARD stays
   in the record and programme verdicts come from the valid session only. After a DISCARD for a failed validity gate (G1, G2 or G3) there is no follow-up without an explicit owner decision, written to
   custody.json first; without it condition 2 reads NOT_MEASURED on this capture. A second DISCARD means condition 2 reads NOT_MEASURED on this capture and the owner decides by a numbered amendment.
4. A SUPPLEMENTARY session (fewer than 20 excerpts) is never reported as condition 2.

## 12. Honest limits (what a pass does and does not show)

One listener, who is informed of everything and is never blind to it. The owner knows the policy, the arms and the hypotheses, and has heard these arms before. The report says so in
these words: "single listener, aware of the policy, the arms and the hypotheses; not a blind test". The result is that listener's preference on these clips, given by pairs whose order
the listener cannot predict and whose identity is hidden only by the file name. It says nothing about other listeners, other nights or other programmes. What guards the result is a fixed
list, not blindness: the position of the shipped clip randomised (9.4 step 3), the trial order generated by script and sealed by a hash before any sitting (order_sha256, 9.6 step 4, B17), the catch
trials (two kinds of floor, six designed identical pairs, a reference trial), the answers committed before the key is opened, and a failed session that stands and a follow-up on new excerpts (9.7).
Further listeners are an owner decision only (0.1, L4): a second listener who does not know the arms would be scored under its own SALT, reported beside the first and never pooled to rescue a
failure; neither the generator nor any agent recruits one. Cost of a second listener: one more person-hour per listener, no generator work; cost of more catch trials: longer sittings and
more gate failures on assumed models.

Arm identity is audible. The estimator renders every slot from a model and has its own timbre (and is level-matched only in active-frame rms, LR1); a listener who
knows the hypothesis can often tell which clip is E, and the fill of the shipped policy may be audible too. Blind labels hide the arm in the file names, not in the ears;
the hidden reference, the floors and the identical pairs are what show that the listener still judges the sound and not the label.

Small numbers and dependence. About 20 excerpts in about 3 programmes. The C half has 3 to 8 excerpts per C_TESTED programme, of which only the non-null ones are informative (4.3); the E half has 2 to 4 excerpts per C_TESTED programme (2 each when six programmes are C_TESTED) and every excerpt of a
C_NOT_TESTED programme (up to 8), 10 to 20 trials in all (rule RE of 9.1, FC11), so
the verdict of a half rests on few excerpts. Each excerpt has at most one trial per alternative, so an excerpt is counted once (11.3, X6); the test trials of one excerpt still share the S audio, the
excerpts of one programme come from one broadcast stretch, one decoder state and one estimator, and several can lie only 20 s apart (MIN_SEP 25 groups); so the trials are not independent and the exact
sums of FC8 are optimistic about independence. With the agreed rule, n_alt = 1, n_ship = 0 already fails a programme. A listener who is indifferent and always says tie never fails (and is stopped by G1 and G2);
a listener whose answers contain a little noise (5 % of trials each way) fails a half of 7 excerpts 23 % of the time, a half of 4 excerpts 16 % of the time, and a session of three C_TESTED programmes
(C halves 7, 7, 6 and E halves 4, 3, 3) 70 % of the time (FC8; 12 % under TOL 2). A FAIL is nevertheless a FAIL of the session (11.8): it is not an alarm to be listened to again and no
post-data audition may overturn or confirm it; the way to learn more is a new full session under a new SALT and new excerpts, reported beside it (9.7). A PASS is real only because ties and
silence are blocked by the validity gate. Power in the other direction: if an alternative were truly preferred in half the excerpts and the shipped policy in 5 % the rule catches it with
probability 0.95 at n = 7 and 0.87 at n = 4 against that one alternative; a weak preference (30 % against 10 %) 0.72 and 0.60 (FC8).

The gate values were set from assumed listener models. G1, G2 and G3_MAX (11.2), Q_S and Q_R (5.2) and TOL (11.3) were chosen from listener models that are
assumptions of the writer, not from data (gate-exact.json); G2 is a sanity line and G1 carries the validity; the one amendment of 13.3 is the only way to change them, after a pilot sitting on the
development panel and before any registered excerpt is rendered. G1 and G3 are looser than the literal wording of protocol 2 and plan 8, and G2 now requires 4 of 6 (the clause 3 of 6 alone is passed by a coin-flipper about
two times in three; with the S_dev clause the old and the new line pass it 0.109, 11.2, X5).

T-E is a stress test on worst-gap windows. Ranking by gap_words (6.4) takes the windows with the most received-unkeyed words (up to 4 S2 groups plus 4 S1 groups, 240
words), the worst gap windows of a programme, not a typical window; the E trials of rule RE take the first ranks of each C_TESTED programme (9.1). Where S conceals the whole of those words and E renders them, a preference for E
there is the test the protocol asks for; it says nothing about the many windows with no gap. In a non-null T-C pair the two clips also differ through decoder-state propagation of the
FILL and SOLVED slots into the rest of the span, so a preference between them is not a clean judgement of the fill (4.3).

S is the policy as the wrapper of 4.2 item 3 makes it: gated on the full eight-column margin (4.2, L8); the pinned receiver code does not yet gate and `receiver_m8.py` does not exist yet, so the S arm
is built by the generator from the pinned scheduler output and the wrapper rules, and gating inputs in the wrapper is not a change to listener v3. If the policy question is answered the other way the S arm and
the C half change, and the amendment rule of 7.5 applies. Development figures made before the wrapper (the 0.699 and 0.750 scores, the Dec-4 renders) used the loose fill and are not quoted as S here (4.2 item 3).

What a VALID PASS shows. The owner, one informed listener listening in pairs, did not prefer conceal-only to the shipped policy, and did not prefer estimator-alone (level-matched,
LR1) to it, more often than they preferred the shipped policy, in each programme listened; the owner rejected the floors and was not beaten by the shipped policy on a
development reference and called the designed identical clips alike. In words for the report: "In a pair session by one listener who was aware of the hypotheses (not a blind test), on N excerpts, the shipped policy
was not worse than conceal-only or estimator-alone in any listened programme" followed by the session line of 11.6.

What it does not show.
- That the shipped policy sounds good, or close to the broadcast original: the reference lives on development music.
- That the shipped policy is better than conceal-only on TCX- or HQ-heavy music. There the two are the same audio or nearly (FC3); a programme with fewer than 3 informative
  excerpts is C_NOT_TESTED and must be reported so; the conceal-only half is measured only on the informative excerpts (ACELP fill in M8-usable keyed groups); the report states how many. CONDITION2_LISTEN reads NOT_MEASURED (conceal-only half under-sampled:
  n informative of N_C_MIN = 20) unless 20 informative conceal-only excerpts exist (6.8, 11.6, FC19): on transform-heavy music this session will often measure the estimator half only, and says so.
- That an unmatched estimator would lose. The estimator is level-matched; unmatched it is about 11 dB quieter (FC5).
- Anything about condition 3 beyond the received-unkeyed words (section 0): PLC of missing groups and the concealment of late groups are not in any excerpt; eligibility needs a
  keyed first group, 4 keyed groups of 8 and no late or missing group; the excerpts are short gap stretches of one to four received-unkeyed groups, not outages. Outages are
  covered by the coverage numbers, not by ear.
- Anything about latency or the playout buffer: the render is the decision rule applied to the recorded slots (D = 4 s, no safety margin, ANALYSIS-SPEC 0.1).
- Any statement for the committer, role-1 key accuracy, or speech. The session says nothing about wrong keys and quotes no error bound for them. A report that quotes the bound of protocol 7 next to this session
  uses exactly this sentence (contract C-10) [PENDING DECISION A5: both]: Outputs say isolated per-candidate role-0 audit. The 0.17 percent bound of protocol 7 (0 errors in 1,782 labelled sealed-TEST groups) was measured with the batch
  harness (shared decoder state, alternative-candidate fallback, neighbour pass); the live gate is a different decision function; on 757 development groups it differs on 1; no bound is claimed for the live
  gate until a registered capture measures its own error rate. The sentence compares the two decision functions on the same inputs (1 of 757 development groups); on the live causal context (previous group only, no next group) 3 of the 552
  merged groups of the Dec-4 pair differ in key (counter 44406886 in ks[0..10], counters 44406372 and 44407189 in role-1 bytes only, all three among the 506 groups accepted by both), a different comparison that does not replace the
  1 of 757 (ANALYSIS-SPEC 3.6).
- Reproducibility across machines beyond the pins (section 3).
- Single-receiver reception. A group is complete when all three phases (12 data units) are held in the merged admitted set, each unit possibly from a different receiver (contract C-5, 4.1); an excerpt
  can therefore hold mixed-receiver groups, whose number is printed per excerpt (`mixed_receiver`, 6.7) and in the session line (11.6), with the count over all complete groups of the frequency-block beside it (`mixed_receiver_all`, 2.4; 1 of 552 on the Dec-4 pair); a listener hears what the merged receivers held, not what one
  receiver would have held.
- Music that was received poorly. Every programme is made of windows that passed the music test, so a figure derived from the session carries the label of 6.1 (A4), which says that the figures cover
  well-received music only and ends with "N of M music windows qualified", N and M printed in the same line.
- The wrapper's effect on S. Where the wrapper removed FILL or SOLVED slots in M8LO groups, S and the pinned receiver's own output differ in those groups; the counts are printed (11.6) and the effect on
  what is heard is not measured (FC18 shows invariance, not a listening result).
- The third number. `listen.n3_solved_sample` is n solved of n eligible slots over the excerpt windows, which are selected worst-gap windows (6.4): a sample, outside every coverage sum, not the N3_solved of a capture (ANALYSIS-SPEC 4.4).

If the session is DISCARD, INCOMPLETE or the excerpts are fewer than 20, condition 2 is "not measured on this capture", stated that way, not as a pass.

## 13. Dry run on development data and tests

13.1 Dry run before the freeze. Done at this revision, with the REAL v3 gate (no PROXY), on development data (`dev0448`, counters 43679422 to 43680000), with
fixtures: the solver chain run by the pinned `hidden_listen_v2.py` (FC14), S by `scheduler.schedule(Config())`, C, the estimator with the call of 4.2 (FC4, FC5), FLOOR(S) at the spec seeds, the dev stand-ins of
selection (FC6), the panel lists (5.1, 5.2), the exact validity-gate and aggregation numbers (FC8, gate-exact.json), the span origin (FC16), the import closure (FC17), the wrapper invariance (FC18) and the stage-1d checks (FC19). Still to
do with the generator in stage 2, before the freeze (all outputs under `work/listen-m1-dry/`, untracked; nothing registered). The checks B1 to B14 run on the development data; B15 to B18 need inputs a development
set does not have, and are exercised as items 4 to 6 say:
1. Adapters from the Dec-4 dry-run output of ANALYSIS-SPEC 6.9 (units_<kHz>.npz, keys_<kHz>.npz, groups_<kHz>.csv, labels_<kHz>.json); the development group sets
   `work/devsets/dev0448.npz` (March, has a TCX-heavy programme 19:45-19:55 and mixed ACELP stretches) and `dev1246.npz` supply the music stretches (dev0448: one programme, 257 eligible
   windows, 11 selectable; dev1246: no programme; FC6).
2. The panel of 5.1 and 5.2 regenerated and compared with the lists of this spec (UT5).
3. Build the kit with the dry-run salt (first 32 hex of sha256("M1-LISTEN-DRY|" + spec sha256 + "|" + selection sha256 + "|1")) and the checks B1 to B14; rebuild twice and compare hashes. The development sets store no usable margin8 (the stored margin field of dev0448.npz and dev1246.npz is neither margin8 nor margin5 and must not be used as margin8 by the stage-2 dev adapter), so FC2, FC3 and FC6 treat every accepted dev group as M8HI, which overstates role-1 FILL and role-2 and role-3 SOLVED slots by at most about 1 to 2 percent (5 M8LO groups of 502) and counts 4 to 6 alternative-candidate acceptances that rule LA would not take (header of 15); B7 and B13 are therefore also run on the synthetic M8LO groups of UT23.
4. B15 (inputs): run the input stage on the Dec-4 dry-run products of ANALYSIS-SPEC 6.9 (block manifests, report.json, the session-manifest.json the dry run writes; the stand-in listen-manifest.json names those blocks); it must pass
   on them and must refuse a copy with one changed byte, a LAMBDA_MS mismatch, a frequency-block with valid false or partial true, a keys file with a row of choice > 0 and a groups file without mixed_rx (UT18).
5. B16 and B17 (custody order): in a temporary git repository under `work/listen-m1-dry/repo` (local commits only, nothing pushed) commit a synthetic amendment and then a synthetic custody.json; the generator must
   accept that order and must refuse a custody commit that precedes the amendment, a render_log entry older than the amendment commit, a listen-manifest.json commit that precedes the amendment commit (part d), phase `kit` without a custody commit, and a trial-order file whose sha256 differs from
   order_sha256 (UT17, UT24).
6. B18: a synthetic selection of 9 excerpts after the replacements stops the build.
7. Score simulated answer files (ideal, alternative better, always tie, random, always first) and check the status and verdict of each (FC11, UT14).

13.2 Tests (synthetic, no network, no registered data; stage-2 target `work/venv311/bin/python -m pytest examples/dec05/m1-capture/tests/test_listen_session.py`):

| id | what | pass |
|---|---|---|
| UT1 | eligibility on random status strings: every clause of 6.2, S5 count, first S1, edge windows, transform share over all words | exactly the windows a naive reference implementation accepts |
| UT2 | ranking and non-overlap on constructed lists (ties in gap and fill, equal c0 distance) | the order of 6.4; separation >= 25 |
| UT3 | allocation: P = 1..8 programmes with n_p in {0, 1, 2, 3, 5, 9, 11}, label families, N_EX = 20; the three cases of allocation-examples.json | rules of 6.5 including reservation, P_MAX, thin, shortfall, never more than 8 per programme |
| UT4 | gap_words, fill_slots (FILL only, M8-usable groups only), fill_m8lo on a toy window with known S1, S2, S5, M8HI, M8LO and idle groups and word classes | the integers worked out by hand |
| UT5 | panel: regenerate the lists of 5.1, 5.2 and 5.3 including the rail skips | byte-equal to panel-registered.csv, panel-pilot.csv and panel-attempt2.csv |
| UT6 | arms on a toy keyed timeline: keep masks of S, C, FLOOR(S); C = S minus FILL and SOLVED; the wrapper of 4.2 item 3 (in an M8LO group role-1 FILL, role-2 SOLVED and role-3 SOLVED removed, role 0 kept; M8HI and idle groups untouched); the origin and padding rules of 4.1 | exact masks |
| UT7 | E placement: runs with gaps, the offset formula, ticks counted from c_origin (3 * (c - c_origin) + p), silence in gaps, partition invariance (+-5 groups) | equal arrays |
| UT8 | level rule LR1: gains, clip to [0.125, 8], peak cap, silent S (g = 1) | exact |
| UT9 | fade, dither, WAV: size 614,444, header, mtime, no rail, dither-only rail re-draws with r + 1 and logs it, identical pair not bit-identical, zip stored, sheet outside the zip | exact |
| UT10 | trial list: counts of rule RE (T = N + n_x + 20, no T-E2), sittings of T / 2 trials differing by at most one, the two test trials of an excerpt never in one sitting, balance to within one, order constraints, determinism, a different SALT differs, kind names sorted as ASCII strings, order_sha256, the generator calls named in 9.4 in the order written | as 9.4 |
| UT11 | scorer: structure errors, void limit and note rule, G1, G2 (4, 1), G3 (VI only; null pairs not in G3) on constructed answer sets at every threshold edge | status as 11.2 |
| UT12 | scorer: n_alt - n_ship = 1 FAIL, n_alt = n_ship PASS, all tie, null C, C_NOT_TESTED, NOT_MEASURED, thin programme, counting per excerpt including a split pair (Appendix F), listing of every `b`, the fields of the session line including the music label, rr_sentence, n of m blocks measured, mixed_receiver_all and listen.n3_solved_sample; the N_C_MIN rule: 19 informative C excerpts of 20 (one null pair) read NOT_MEASURED (conceal-only half under-sampled: 19 informative of 20) with the programme verdicts printed beside, 20 of 20 read PASS or FAIL, a FAIL of the E half with 12 informative read NOT_MEASURED with the FAIL printed beside, a void T-C trial is not informative, excerpts null by construction are counted | as 11.3, 11.4, 11.6 |
| UT13 | scorer calibration: P_noise_fail against a brute-force enumeration | equal to 1e-12 |
| UT14 | end-to-end on a tiny synthetic span with a stub decoder: kit and scorer round trip with simulated listeners | status and verdict as expected |
| UT15 | the generator refuses to build S as "shipped" when the v3 model, a solver pin or an interpreter version is missing or differs; no PROXY mode | refusal |
| UT16 | selection and kit are byte-identical across two runs and with `--jobs 1` and `2` | equal sha256 |
| UT17 | custody: key hash mismatch refused; order_sha256 mismatch refused; selection hash checked; phase `kit` refused without the committed selection hash (B16 part c), a listen-manifest.json commit that precedes the amendment commit refused (part d); no arm hash, and no key.json or selection.json in the committed files before scoring or after a DISCARD or INCOMPLETE session (9.7) | refused |
| UT18 | refusals: a frequency-block with valid false or partial true (listed, its programmes unused and counted in K, the other blocks of the frequency still read, n of m blocks measured), a keys file with a row of choice > 0 (legacy_choice), a groups file without the column mixed_rx (missing_column_mixed_rx), an untracked block manifest, a constants mismatch, a session-manifest.json hash mismatch; casting: counters to int64 and margins to float64 exactly, the test on the float32 value (4.999999523162842 is M8LO, 5.0 is M8HI) | refusal and listing; equal after the cast |
| UT19 | the constants printed at start (N_C_MIN included) equal the tables of section 6, 9.3 and 11.2 of this file, and the pins printed equal the tables of section 3 and the pin table of ROLE1-TRUTH-SPEC 3.12 (which the one pin script generates, 3.5) | equal |
| UT20 | replacement pool: near-silence and rail replacements in rank order, empty pool, ids assigned after replacement, flo_index fixed before replacement, N_BUILD_MIN after the last replacement (B18) | as 6.6, 6.9 |
| UT21 | span origin: a programme whose c_start has no admitted unit (the first counter with an admitted unit is later): c_origin is that counter, the stream, the FLOOR draws and the E ticks are counted from it, padded groups are counted; a start that has an admitted unit gives c_origin = c_start | as 4.1, FC16 |
| UT22 | import closure: the run-time check of B14: the repo files loaded by a stub generator run, by the solver processes and by the E call lie in the pin list; a file outside the list, or a changed hash, refuses | refusal |
| UT23 | wrapper: random bytes planted in ks[11..15] of M8LO groups give the same slot decisions as zeros; in M8HI groups other bytes change the fill (the wrapper is not a no-op there); M8LO groups have no role-1 FILL and no role-2 or role-3 SOLVED slot | equal and different as stated |
| UT24 | custody and attempts: attempt 2 refused without follow_up_reason, attempt 3 always refused; attempt 2 excludes every window of attempt 1 and its MIN_SEP neighbours and uses the panel list of 5.3 (no window of 5.1) with the memory-assisted label and panel_fresh 9; a DISCARD for a failed validity gate needs the owner decision; key and selection withheld after DISCARD and INCOMPLETE and published in the scoring commit after a VALID scoring, PASS or FAIL; trial-order.json byte-stable | as 9.7 |

13.3 Pilot sitting and the one numbered amendment (L5). A pilot sitting on the DEVELOPMENT panel only (no registered excerpt exists in it, none is rendered for it), run
after the freeze commit, before the commit of listen-manifest.json and before any registered excerpt is rendered. It gives the owner's identical-pair noise, floor and reference behaviour, clip format and timing.
- Pilot kit: built by `listen_session.py kit --pilot` from the pinned development streams; no registered replay output is read. 24 trials in one sitting (about 10 minutes):
  PF-R 6 (REF vs FLOOR(R) on pp00..pp05, draws tag 43), PF-S 6 (S_dev vs FLOOR(S_dev) with Q_S = 0.80 on pp00..pp05: keep = (slot index mod 4 == 0) & (default_rng([20261205, 44, panel_index]).random(n_slots) >= 0.80), whole stream decoded, window cut), PR 6 (REF vs S_dev on pp06..pp11), PI 6
  (REF vs a second copy of the same REF clip, independent dither, on pp06..pp11). The a-arm plays first iff the pilot window index is even (three of six in each kind, no random draw); the
  order is `g = default_rng(int.from_bytes(sha256(("M1-LISTEN-PILOT|" + spec_sha256 + "|order").encode("ascii")).digest()[:8], "little"))`, accepted seq = [rows[i] for i in g.permutation(24)] with
  no three consecutive trials of one kind, at most 200,000 attempts. Clips, fade, dither (stream [SEED, 31, k, r] with k = 2 * (position - 1) + (0 or 1)), WAV and zip as 9.5; a pilot clip with a rail sample before
  dither stops the pilot build (none exists in the fixtures: `panel-pilot.csv`, `panel-pilot-floor-sdev.csv`).
- Pilot scoring: `listen_session.py score --pilot` prints, per kind, the counts of a, tie, b, void and the per-window answers; it computes no verdict. The pilot answers are development data;
  they enter no registered number.
- What the amendment may change, once: G1 (the 7-of-8 and 3-per-kind thresholds), G2 (REF >= 4, S_dev <= 1), G3_MAX, Q_S (to 0.50 at most as the one fallback, level -8.5 dB and LSD 11.5 dB, or
  to a value between), Q_R, TOL. It may not change N_EX, the trial counts, E_TARGET, RE_MIN, the selection rule, the panel lists, the arms or any rule of sections 4 to 9. Evidence it must cite: the pilot answers (sha256) and the
  counts above; the pilot's floor level cues (FLOOR(S_dev) at Q 0.80 is -8.1 dB at the median against S_dev; at Q 0.50 -2.8 dB) are the reason Q_S is the one value that may move.
- Form and timing: Amendment 1 is a numbered paragraph in section 17 that opens, at the start of a line, with the words given in B16 (which is how its commit is found), with the date, the pilot answers file sha256, the old and the new value of each changed
  constant, the statement that the new values rest on the pilot answers and the counts above and on nothing that depends on the registered supply, and the sentences "no registered excerpt has been rendered" and "listen-manifest.json has not been
  committed"; it is committed after the pilot answers, before listen-manifest.json is first committed and before custody.json first exists, so that `git merge-base --is-ancestor <amendment commit> <listen-manifest.json commit>` and the same
  for custody.json hold (checked by the generator: B16 parts c and d). The spec file then has a new sha256 and the SALT follows it. At most one amendment of the values named above is permitted before the registered render; a second one makes the
  generator refuse. If the pilot is not run, the values of this spec stand.

## 14. Questions of stage 1: closed, converted or pending

Every open question of stage 1 is closed here or converted to a pending decision in Appendix E; nothing is hidden elsewhere.

| stage-1 id | question | now | where |
|---|---|---|---|
| OQ1 | meaning of conceal-only after the estimator withdrew from gaps | C = role-0 exact only, null by treatment, C_TESTED rule | 4.2, 4.3, 6.8; L1 |
| OQ2 | add arm G | closed: off (the GAPONLY outcome is known: conceal above estimator in 4 of 4; protocol section 4 amended at da5538d3) | 4; D1; new question L2 (does the E half stay) |
| OQ3 | level-match E to S | LR1 applied | 8; L12 |
| OQ4 | aggregation rule against tolerance 2 | TOL = 1 (the agreed text) written into the frozen text | 11.3; L7 |
| OQ5 | reference source | option A (development panel) applied | 5; L3 |
| OQ6 | second listener | single informed listener applied, never called blind; a second listener is an owner decision, scored under its own SALT and never pooled (0.1, 12, 11.8) | 0.1, 12, 11.8; L4 |
| OQ7 | pilot sitting | after the freeze, before listen-manifest.json and any registered render, with one amendment | 13.3, B16; L5 |
| OQ8 | floor type and values | frame-loss floors, Q_R 0.90 and Q_S 0.80 frozen, Q_S 0.50 the one fallback by amendment | 5.2, 13.3; L5 |
| OQ9 | a wholly identical conceal-only half | closed: never a PASS; C_NOT_TESTED and NOT_TESTABLE_IDENTICAL | 6.8, 11.3; L1 |
| OQ10 | units file and solver outputs | closed: units_<kHz>.npz is in ANALYSIS-SPEC 6.2; the generator runs the solver | 2.1, 4.2 |
| OQ11 | N_EX and per-programme n | closed: 20 (protocol minimum), 3 to 8, below 20 NOT_MEASURED | 6.5; L9 |
| OQ12 | repeat after a DISCARD | closed: at most one follow-up in all, key and selection withheld after DISCARD or INCOMPLETE, new SALT and new excerpts, reason written first, none after a failed validity gate without an owner decision | 9.7, 11.8; L11 |
| new | reserved programme slots and sitting length | applied | 6.5; L6 |
| new | S gated on M8 | applied through the wrapper of 4.2 item 3 (role-1 FILL and role-2 and role-3 SOLVED removed in M8LO groups; C-3) | 4.2; L8, X3 |
| new | PLC of missing groups for condition 3 | not covered | 0; L10 |
| new | pooling of capture nights | all registered blocks | 2.3; L13 |
| new | size of the estimator half (Mythos Q5) | about 10 trials by rule RE, drafted as a plan amendment | 9.1, Appendix F; L2 |
| new | G2 as a sanity line, G1 and G3 against the literal wording | G2 (4, 1); G1 7 of 8, G3 one pair of six; literal alternative costed | 11.2; L5, X5 |
| new | aggregation per excerpt | one trial per excerpt and alternative, so the unit is the excerpt | 9.1, 11.3; X6 |
| new | span origin, import-closed pins, custody of the key (withheld after DISCARD or INCOMPLETE only) | applied | 4.1, 3.5, 9.7; L11 |
| new | conceal-only half with fewer than N_C_MIN = 20 informative excerpts (contract check G5, D3-5) | CONDITION2_LISTEN NOT_MEASURED (conceal-only half under-sampled), verdicts of both halves printed beside it; reachable only if all 20 excerpts are informative | 6.8, 11.6, FC11, FC19; L1 |
| new | validity panel of the follow-up session (re-review change 6, D3-9) | disjoint list of 5.3, 9 of 10 windows not heard before, memory-assisted label | 5.3, 9.7; L11 |
| new | keys fields, mixed_rx, per frequency-block refusals, casting (G1, G2, G3, D3-1 to D3-3) | applied as ANALYSIS-SPEC 3.3, 3.6, 6.2 and the interface paragraph write them | 2.1, 2.2, 2.4; A2 |
| new | departures from frozen protocol and plan text (G6, D3-6) | listed as A-1 to A-8 in the Departures table of ANALYSIS-SPEC 8.5; this spec's rows are named in Appendix E | Appendix E, F |

## 15. Feasibility results (FEASIBILITY CHECK ON DEVELOPMENT DATA; method checks, not results)

All run with `nice -n 10`, on this machine (4 cores shared with one other job), at HEAD 461bb952 (the stage-1b fixtures were made at fa025fda and the stage-1c ones at c340c67f; no pinned file changed in between, 3.1), scripts in
`sources.json`, outputs in the fixtures. "S" is the shipped arm with the REAL v3 gate (`Config()`, solver run by the pinned chain) wherever a line says S; stage 1 used a PROXY (role 0 exact plus role-1
fill) and every number below was regenerated. The development sets store no usable margin8: the stored margin field of `work/devsets/dev0448.npz` and `dev1246.npz` is neither margin8 nor margin5 of the pinned solver (it equals margin8 within 0.01 in 2 of 1,805 accepted rows, in 0 of the 502 of the FC2 span) and must not be used as margin8 by the stage-2 dev adapter. FC2, FC3 and FC6 therefore treat every accepted dev group as M8HI, and the wrapper of 4.2 item 3 is the identity there (B13); this is a declared simplification, not a fact about the data. Checked at stage 1e with the pinned solver as a black box (`scripts/group_text_keys.py` imported read-only, `solve_group` on the unit tails of the stored rows, margin8 = the minimum over all eight columns, margin5 = over the first six, key bytes 0 to 11; a throwaway script, not one of the fixtures): of the 502 accepted rows of the FC2 span, 9 have margin8 < 5.0; 5 of them are genuine M8LO (margin5 >= 5.0 and the stored ks[0..11] equals the top candidate: counters 43679448, 43679490, 43679506, 43679771, 43679813; 1.0 percent of 502) and 4 are acceptances by an alternative candidate (margin5 < 5.0 and the stored key is not the top candidate: counters 43679524, 43679536, 43679847, 43679859); 6 of the 502 rows have a stored key that is not the top candidate (those 4 and counters 43679637, 43679960); over all accepted rows of the two sets 14 of 1,805 are genuine M8LO (stored ks[0..11] equal to the top candidate; 12 if all 16 key bytes must equal it) and 23 of 1,805 have margin8 < 5.0. The FC2, FC3 and FC6 numbers therefore overstate role-1 FILL and role-2 and role-3 SOLVED slots by at most about 1 to 2 percent (5 M8LO groups of 502 on the FC2 span) and count 4 to 6 alternative-candidate acceptances that rule LA would not take; the registered capture carries the real margin8 (2.1), and a stage-2 adapter that recomputes margin8 with the pinned solver and declares M8LO from it would replace this simplification (not done here);
the wrapper itself was exercised only by the perturbation runs of FC18, on groups declared M8LO. The lines FC1 to FC4, FC6, FC9, FC10, FC12 and FC13 are those of stage 1b, and FC5, FC7, FC14, FC15, FC17 and FC18 those of stage 1c, not re-run at stage 1d; the
lines marked as regenerated at stage 1d (the session-level lines of FC8, FC11, the label of FC16) and FC19 are new.

FC1 class mix on the real mode_mix 300 s windows (`fc1-class-mix.json`; stage 1 used counter windows and its transform shares were wrong). dev0448, 7 windows from
2026-11-24T19:45Z (label, transform share / ACELP share of the words of roles 1-3 in accepted groups): TCX-heavy 1.00 / 0.0 %, TCX-heavy 1.00 / 0.0 %, HQ-heavy 0.86 / 14.2 %,
mixed 0.85 / 15.1 %, speech 0.40 / 63.0 %, HQ-heavy 0.97 / 2.8 %, too-few-words 0.67 / 36.8 %; one programme (19:45, 10 minutes, TCX-heavy). dev1246, 4 windows: speech
0.33 / 63.9 %, mixed 0.88 / 11.9 %, speech 0.29 / 70.8 %, too-few-words 0.22 / 76.5 %; no programme. The conclusion stands: transform-heavy music has little role-1 ACELP fill.

FC2 S against C on dev0448, counters 43679422 to 43680000 (579 timeline groups, 564 rows, 502 accepted; `fc2-fc3-null-real-gate.json`): good slots S 8059 (EXACT 7530, FILL 374 of which 78
carry solved role-1 gain bits, SOLVED 155: role 2 67, role 3 88), C 7530, so 529 slots differ; RMS over the whole span S -28.84 and C -28.84 dBFS, over active frames -26.68 and
-26.68 dBFS (stage 1 labelled the whole-span values as active-frame); 13,171 of 34,740 frames have some sample differing (decoder memory propagates the difference); 227 of 572
stride-1 windows of 8 groups contain a differing frame. Decode 8.9 s per arm for 579 groups (15 ms per group); scheduler 0.2 s.

FC3 inside the dev TCX-heavy programme (mode_mix, 19:45-19:55, counters 43679266 to 43679765, the part present in the set), S and C are sample-identical; the first differing frame and the
first keep-mask difference are in counter 43679774, after the programme ends. Of 72 non-overlapping 8-group windows of the span, 28 differ. NULL BY TREATMENT, not by samples: of the 220 stride-1
windows at or after counter 43679774, 41 have identical keep masks for S and C and 0 of those 41 are sample-identical (error energy of S minus C relative to the window energy: median 0.2 dB,
p10 0.0, p90 0.3, max 0.4). Stride-1 windows with FILL >= 12: 37 of 572; with SOLVED >= 1: 86; with FILL = 0 and SOLVED = 0: 386; with FILL = 0 and SOLVED > 0: 0. This is why B8 asserts mask
equality and never sample identity (4.3).

FC4 estimator on the same span: 18.2 s for 564 rows (about 31 ms per group), no rail samples, one rendered file; windows of 8 groups rendered with +-5 groups of context equal the whole-span
render in 4 of 4 random windows (max abs difference 0).

FC5 levels (dev0448 span, 72 non-overlapping 8-group windows; `fc4-fc5-fc12-level-history.json`): windows with S above -50 dBFS: 50; E minus S rms difference median -11.46 dB (p10 -12.22,
p90 -3.70, min -12.44, max +0.78), 92 % beyond 3 dB; C minus S mean -0.02 dB, max abs 0.81 dB (stage 1, proxy: 0.00 and 0.42). Windows with S at or below -50 dBFS: 22; S median -70.7 dBFS, E median
-33.7 dBFS (E fabricates energy in near silence), hence the near-silence replacement of 6.6. Rule LR1 over the 50 windows (regenerated at stage 1c with the rule as written, L_S and L_E over the frames active in S, `lr1-regenerated.json`): gain median 3.88 (11.8 dB), range 0.95 to 4.20, clamp and peak
cap counted and never bound; after the gain E minus S median +0.41 dB (p10 0.00, p90 1.97). The stage-1b figures (3.86, 0.95 to 4.23, +0.47, 1.66) took L_E over the frames active in E and are withdrawn.

FC6 selection rule on dev data (stand-in for replay output, accepted = S1, otherwise S2, all three units admitted; speech excluded by TR_MIN; `fc6-selection.json`): dev0448 has one programme (TCX-heavy,
10 min, label from mode_mix): 257 eligible stride-1 windows, 109 with gap_words >= 60, 0 with fill_slots >= 12 (FILL only), 11 selectable at MIN_SEP 25 (top by gap: 240, 180, 120, 120, 120, 60, 60,
60 words); 0 of the first 3 selected would be C-informative, so the programme would be C_NOT_TESTED (6.8). dev1246 has no programme under the thresholds (windows speech, mixed, speech, too few words).
The dev sets are not capture-like (no deadline, no S5).

FC7 supply on a rough real night (regenerated at stage 1c from a committed input; Dec-4 merged pair, speech content, so only the supply of statuses is tested, 6140 kHz, 1287 counters between the first and the last held counter: S1 506,
S2 46, S5 266, S6 469; input `fc7-counter-status.csv`, one row per counter with phases_held, accepted and status, result `fc7-supply.json`): 196 eligible windows, 21 selectable at MIN_SEP 25 (16 with gap >= 60), longest run of consecutive
complete groups 23; per 500-group block 9, 7, 5 selectable. Variants (eligible / selectable / selectable with gap): no S5 allowed 134 / 17 / 13; last group also S1 124 / 17 / 13; MIN_S1 3 134 / 17 / 13; first group not required to
be S1 148 / 17 / 14; MIN_SEP 40 196 / 15 / 13; MIN_SEP 8 / 12 / 16: 37 / 31 / 27 selectable (21 / 20 / 18 with gap). Supply is thin on a rough night: about 0.8 selectable windows per minute of airtime (21 in 25.7
minutes). S5 groups count 20 gap words each in this check (the held-unit counts of the replay output are not in the input), which does not change the test gap_words >= 60. Reconciliation with the dry run of ANALYSIS-SPEC 6.9 (1500
counters on air; S1 506, S2 46, S5 266, S6 530, S7 152): the 1287 counters here are the 1500 minus 213 that lie outside the held range (61 of the S6 and the 152 of the S7), and S1, S2 and S5 are equal; the 6140 kHz
pair and the speech content are the same fixture.

FC8 properties of the aggregation rule (per-alternative lines as at stage 1c, session-level lines regenerated at stage 1d; no data; exact sums; `fc8-aggregation-rule.csv`, `fc8-session-level.json`): fail iff n_alt - n_ship >= TOL, ties ignored; the unit is the excerpt, one trial per excerpt and alternative
(9.1), so n counts excerpts. Per programme and alternative, n = 1 / 2 / 3 / 4 / 5 / 7 / 10, TOL = 1: noise 0.10 (each side 0.05): 0.050 / 0.0925 / 0.129 / 0.160 / 0.186 / 0.229 / 0.275; noise 1/3: 0.167 / 0.250 / 0.296 / 0.325 / 0.344 / 0.369 / 0.391;
random 3-way answers 0.333 / 0.333 / 0.370 / 0.383 / 0.395 / 0.410 / 0.424; shipped truly better (0.5 vs 0.05): 0.050 / 0.048 / 0.038 / 0.029 / 0.021 / 0.012 / 0.005; alternative truly better (0.5 vs 0.05): 0.500 / 0.700 / 0.804 / 0.866 / 0.906 / 0.952 /
0.982; weak (0.3 vs 0.1): 0.300 / 0.450 / 0.540 / 0.602 / 0.649 / 0.718 / 0.788. Tolerance variants per alternative, TOL 1 / 2 / 3: n = 7: noise 0.10: 0.229 / 0.035 / 0.003; noise 1/3: 0.369 / 0.158 / 0.048; power strong 0.952 / 0.856 / 0.672, weak 0.718 / 0.477 / 0.243;
n = 4: noise 0.10: 0.160 / 0.013 / 0.001; noise 1/3: 0.325 / 0.090 / 0.013; strong 0.866 / 0.616 / 0.288, weak 0.602 / 0.278 / 0.073; n = 10: strong 0.982 / 0.943 / 0.859, weak 0.788 / 0.606 / 0.397. Session level, noise 0 / 0.10 / 1/3 (noise 0 gives 0.000 in every structure; B to F list noise 0.10 / 1/3), TOL 1
(and TOL 2 in brackets), by the structures of rule RE (halves are C and E halves of the programmes): A three C_TESTED programmes, C halves 7, 7, 6 and E halves 4, 3, 3 (6 halves): 0.000 / 0.701 / 0.915 (0.000 / 0.117 / 0.510); B one C_NOT_TESTED programme, C 7, 6 and E 7, 3, 3
(5 halves): 0.644 / 0.873 (0.106 / 0.461); C two C_NOT_TESTED, C 6 and E 7, 7, 2 (4 halves): 0.574 / 0.808 (0.095 / 0.407); D none C_TESTED, E 7, 7, 6 (3 halves): 0.531 / 0.744 (0.093 / 0.390); E six C_TESTED programmes of 3 to 4 excerpts, C 4, 4, 3, 3, 3, 3 and E 2 each (12 halves): 0.773 / 0.980
(0.066 / 0.455); F N = 10, two programmes of 5 (4 halves): 0.562 / 0.815 (0.075 / 0.391). For comparison the stage-1b structure (C 7, 7, 6 and E 7, 7, 6 counted as trials with T-E2, now retired): 0.780 / 0.935 (0.178 / 0.628).
The stage-1c text quoted the noise-1/3 session lines from a run with noise 0.33 (0.165 per side); they are regenerated with exactly 1/3 and move by 0.001 to 0.006, and the TOL 2 value of structure C at noise 0.10, quoted as 0.096, is 0.095 (a double rounding of 0.09546). A noisy but unbiased listener
therefore fails the session about 0.5 to 0.8 of the time under TOL 1 at noise 0.10; this is the cost of the agreed rule (L7) and it is why a FAIL is never read alone (12).

FC9 validity panel (the lists of 5.1 and 5.2, `panel-registered.csv`, `panel-pilot.csv`): registered panel, mean rms REF -23.65 dBFS, S_dev -25.21, FLOOR(R) -29.82; mean LSD against REF: S_dev 9.27 dB, FLOOR(R) 21.91 dB; no rail sample in
any of the ten windows after one skipped candidate (seashore start 15, 5 rail samples in FLOOR(R)). Pilot panel (12 windows): mean rms REF -21.68, S_dev -23.32, FLOOR(R) -27.40; LSD S_dev 9.16 dB, FLOOR(R) 21.29 dB. Stage 1's
FLOOR numbers (-28.4 dB, 22.05 dB) moved with the seed; these are at the spec seeds.

FC10 clip format with the revised calls of 9.5 (`fc10-clip-format.json`): WAV 614,444 bytes = 44 + 2 * 307,200; the header of two clips is identical; two copies of one excerpt with independent dither differ by at most 2 LSB and are not
bit-identical; the dither alone moves a sample by at most 1 LSB from the faded value; the re-draw with r + 1 differs from r = 0; stored zip entries have equal sizes and two distinct CRCs; the zip is byte-identical on rebuild.

FC11 reference trial builder and scorer (regenerated at stage 1d, with the session line of 11.6; `fc11-builder-scorer.json`; synthetic excerpts, throwaway code with the calls of 9.4 and the rules of 11): eight structures with rule RE, listed as trials T / per sitting / T-C / T-E: A three C_TESTED
programmes of 7, 7, 6 excerpts: 50 / 25 / 20 / 10 (E halves 4, 3, 3); B programme 0 C_NOT_TESTED: 44 / 22 / 13 / 11; C programmes 0 and 1 C_NOT_TESTED: 42 / 21 / 6 / 16; D none C_TESTED: 40 / 20 / 0 / 20; E six C_TESTED programmes of 4, 4, 3, 3, 3, 3: 52 / 26 / 20 / 12;
F N = 10, two programmes of 5, both C_TESTED: 40 / 20 / 10 / 10; G N = 13 (8 and 5, both C_TESTED): 43 / 21 and 22 / 13 / 10; H six programmes of 4, 4, 3, 3, 3, 3 with three C_TESTED (programmes 2, 3 and 5; stage 1c labelled it with two, the counts are unchanged): 46 / 23 / 9 / 17. In every structure: no excerpt has both test trials in one sitting, the VF-S and VI excerpts are disjoint,
every validity kind is split between the sittings to within one (VR 3 and 3, VI 3 and 3, VF-S 2 and 2, VF-R 2 and 2), each stratum is balanced to within one (A: T-C 10 of 20 with the a-arm first, T-E 5 of 10, VF-S 2 of 4, VI 3 of 6, VF-R 2 of 4, VR 3 of 6), the builder is deterministic and salt-dependent, and an order
satisfying the constraints was found in at most 307 attempts (cap 200,000) over 30 salts per structure (medians 7 to 85, maxima 20 to 307). Simulated listeners (all structures): ideal (S always better, ties elsewhere) VALID, every programme PASS (a C_NOT_TESTED programme on its E half only); the alternative
better in every T-E trial VALID, every E half FAIL; the alternative better in every T-C trial VALID, every C half FAIL; always tie, random answers and always first DISCARD. Session line under the N_C_MIN rule (6.8, 11.6), ideal listener, structures A and B built with one null T-C pair as the builder does: A 19 informative of 20, NOT_MEASURED (conceal-only half
under-sampled; 20 and PASS without the null pair); B 12 (13 without it), NOT_MEASURED; C 6, D 0 and H 9, NOT_MEASURED; E 20, PASS; F and G (10 and 13 excerpts) NOT_MEASURED as SUPPLEMENTARY; the alternative better in every T-C or every T-E
trial reads FAIL only in E, and NOT_MEASURED in the others with the FAIL verdicts printed beside it. The gate pass probabilities under the ASSUMED listener models are in 11.2.

FC12 render causality (dev0448, S with the real gate, 8 windows at group offsets 288, 306, 324, 351, 368, 380, 509, 563): decoding from a lead-in of 0, 1, 2, 5, 10, 25, 50, 100, 200 groups instead of the span start changes the window in 8, 8, 8, 7, 7, 5, 5, 5, 5 of
8 windows; at 200 groups the error energy relative to the window is -2.7 dB at the median (min -46.1, max +0.3). A decode from the span start to the window end equals the full-span decode inside the window in 4 of 4 windows (bit-identical). The stage-1 reviewer's windows
differed in 8 of 8 at every lead; stage 1 had understated the history dependence (6 of 8 at a lead of 10). Hence the span start rule of 7.1 step 2 is normative.

FC13 FLOOR(S) on the real-gate S of dev0448 at the spec seeds (`fc13-floor-s.csv`; the first 20 non-overlapping 8-group windows with S above -50 dBFS, flo_index = 0..19): drop probability 0.5 / 0.8 / 0.9 of the kept slots: level versus S median -8.5 / -13.8 / -17.5 dB (p10 -10.3 / -15.9 / -19.7,
p90 -6.7 / -12.6 / -14.3), LSD versus S median 11.5 / 24.4 / 33.2 dB, no rail sample. Q_S = 0.80 matches the panel floor's LSD (21.9 dB); the level cue is the reason Q_S is the one value the amendment may move (13.3).

FC14 solver wall time and build budget (`solver-timing.json`, `solver-timing-acelp-slice.json`; see 7.4): the shipped chain on the 579-group dev span with 502 live groups: 199.3 s in all (LSF 162.9 s, gain 25.5 s, pitch 0.5 s, stream and base decode 9.9 s, setup 0.5 s), 0.376 s per live group for the solver stages, 0.344 s per span group for the
whole chain; it solved 69 role-2 and 69 role-3 (group, role) pairs and the v3 gate accepted 9 and 11 of them (155 SOLVED slots). On an ACELP-rich slice of 77 groups (65 live, counters 43679422 + 77 groups) the LSF stage alone took 77.0 s, 1.185 s per live group, 3.8 times the 0.313 s per live group of the LSF stage on the whole span (157.1 s over 502 live
groups; the pitch stage failed on the slice with an IndexError in `pitch_solve.py`, frozen code, not changed). Budget: 0.4 to 1.2 s per live group plus about 0.06 s per span group for the arms, 1.4 h to 3.4 h for six 30-minute programmes and 2.7 h to 6.9 h for six 60-minute programmes on one core; the stage-1b budget (0.44 s per span group) was the low end.

FC15 pins and restore (`pins.json`, `keyed-listen-equality.json`, `evs-c-tree.csv`): at HEAD 461bb952 all 43 pins equal their stage-1c values (recomputed by one script into `pins.json`; no file differs and the EVS tree hash is equal) and the 35 pins of the first revision equal their values at fa025fda (the comment-only change of mode_mix.py, ANALYSIS-SPEC 6.5, was already in fa025fda); 8 files of the import closure (FC17) were added at stage 1c, 43 rows in all, and the row of `receiver_m8.py` is
filled by the pin script at the freeze (3.5); 18 of the 35 first-revision files are equal to lines of the repository manifests and one (keyed_listen.py) is not, 16 are in no manifest; the model, devvals.npz and EVS_dec_lsfsweep were restored from the local ref origin/data-dec03-handoff by four explicit paths (3.4) and `sha256sum -c` against the two manifests passed for
their lines; `scripts/keyed_listen.py` differs from the live-v3 manifest line (6c60eb40...) because it gained merge code after it, and its `keyed_timeline` output on the dev0448 span (first counter, frames, keep mask, kinds) equals that of the manifest-version copy (taken from commit 75b5c392, scratch only). Interpreters (3.3): the driver side adds pystoi 0.4.1 (installed, not imported on any pinned path) and threadpoolctl 3.8.0 (imported by the E call).

FC16 span origin (`span-origin-lead4.json`, `span-origin-lead25.json`; dev0448 counters 43679422 to 43679640 with the first 4 and the first 25 present counters of the set removed, c_origin 43679426 and 43679448, that is 4 and 26 counters after c_start because the set lacks some counters): the S decode of an 8-group window is sample-identical whether the stream starts at c_origin (the shift
that `keyed_timeline` does) or is padded with lost frames back to c_start (0 of 307,200 samples differ in both cases), because leading lost frames leave the decoder in its initial state; FLOOR(S) drawn with the same seed differs (270,438 and 214,135 of 307,200 samples), because slot i of the draw is slot i of the stream and the two streams start at different counters, and the same
holds for the E ticks; cutting the shifted stream at the padded offset (c0 - c_start) gives another window. Hence the origin rule of 4.1 and 7.1 step 2 (UT21).

FC17 import closure (`import-closure.json`, `pins.json`): a sitecustomize hook dumped every repo file loaded, at process exit, by the pinned chain (the driver `hidden_listen_v2.py` and the solver processes `lsf_joint.py`, `pitch_solve.py`, `gain_solve.py` under Python 3.13, the keyed-directory writer) on the 564-group dev0448 span and by the E call of 4.2 on 30 groups of it: 27 repo files, 19
pinned at the first revision and 8 not (`build_evs_gcc_independent.py`, `check_evs_origin.py`, `compare_evs_group.py`, `evs_direct_acoustics.py`, `evs_direct_tcx.py`, `received_evs_packets.py`, `render_continuous.py`, `tail_fill_audit.py`), all 8 pinned now (3.5); the static import graph of the pinned scripts reaches 55 files, 24 of them neither pinned nor loaded in these runs (listed in the fixture), which is why B14 and
UT22 check the run-time set and not the static list. Two of the 8 files change what arm E renders.

FC18 role-1 dependence and wrapper invariance (`role23-role1-dependence.json`, `fc18-wrapper-invariance-perturbed-span.json`, `fc18-wrapper-invariance-perturbed-solved-groups.json`; development data, groups declared M8LO because the development sets store no usable margin8 (declared simplification, header of 15); ks[11..15] made wrong by XOR 0x55): (a) on the 77-group slice (65 live) the LSF solver records of the 5 perturbed groups change in 4 of 6 cases (role 2: 2 of 3, role 3: 2 of 3, key pair changed in 2) and 0 of the
49 records of every other group change (max confidence difference 0.0), neighbours at offsets 1 and 2 included: the dependence is real for role 3 as for role 2 and is group-local (the pitch stage failed on that slice, FC14); (b) 23 groups of the 564-group span perturbed and declared M8LO: without the wrapper 16 role-1 fill slots differ, with the wrapper 0 slots differ (the 23 groups carry no SOLVED slot); (c) the 16 groups that carry all 155 SOLVED slots perturbed: without the wrapper 98 role-2 and role-3 SOLVED slots change (67 and 31) and 25 of the 155 stop
passing the v3 gate, 189 slots differ in all (91 role-1 fill), and with the wrapper 0 slots differ (the wrapper cut 246 slots in the base run and 221 in the perturbed run, equal after the cut). The wrapper is the identity where no group is M8LO (B13). Invariance was shown in these two runs on one development span; it is the design property of the rule, not a proof for other data.

FC19 stage-1d small checks (`fc19-stage1d-small-checks.json`, `keys-fields-dec4.json`, `panel-attempt2.csv`, `panel-attempt2-skips.json`; development data, throwaway scripts in `sources.json`): (a) informative conceal-only excerpts: the best case of the
N_C_MIN rule by structure of FC11 (no null pair, every non-null excerpt of a C_TESTED programme informative) is A 20, B 13, C 6, D 0, E 20, F 10, G 13 and H 9 informative excerpts of N_C_MIN = 20, so CONDITION2_LISTEN can read PASS or FAIL in
the best case only in A and E (F and G are supplementary at 10 and 13 excerpts), reads NOT_MEASURED (conceal-only half under-sampled) in every other structure, and in A and E as soon as one excerpt of a C_TESTED programme is null or one T-C
trial is void; (b) the N3 sample on dev0448 (counters 43679422 to 43680000, 564 rows, 502 accepted, every accepted group counted M8-usable because the set stores no usable margin8, a declared simplification, header of 15): 750 eligible role-2 and role-3 ACELP slots (373 and 377), 155 solved by the real
v3 gate after the wrapper (67 and 88), so n3_solved_sample = 155 of 750 over the whole span, a proxy for the sample over excerpt windows; the 374 eligible role-1 slots equal the 374 FILL slots of FC2; (c) mixed-receiver count on the Dec-4 merged
pair (6140 kHz, speech content, 552 complete groups, S1 506, S2 46): 1 group is mixed-receiver (window 2026-12-04T22:10Z, 82 complete groups; 0 in the five other windows); (d) key fields on the same pair (2.4): choice 0 in 548 rows and -1 in 4,
no accepted group with choice != 0, rescue 0 in all 552, alt_choice >= 1 in one group (44407245), margin text exact float32 widenings, M8HI 495, M8LO 11, idle 0, and the float32 neighbour below 5.0 is M8LO; (e) the follow-up panel (5.3): 32
eligible starts, 10 in 5.1, 12 in 5.2, 10 in neither; happy start 45 skipped (47 rail samples in S_dev); 9 windows not heard before and pp00, mean rms and LSD as stated in 5.3.

## 16. Unverified

- No registered data was read and nothing here is a result. The registered music supply (excerpts per programme) is unknown; the shortfall rule exists for that. FC7 is a supply of statuses on speech; its input is now committed (`fc7-counter-status.csv`) but is not music.
- The wrapper, the generator, the replay and `units_<kHz>.npz` do not exist yet. `receiver_m8.py` is specified (ANALYSIS-SPEC 3.12) and unpinned until it exists; the M8 rule was run only inside the perturbation runs of FC18, on groups declared M8LO, because the development sets store no usable margin8 (declared simplification, header of 15) (the Dec-4 dry run of ANALYSIS-SPEC has 495 of 506 S1
  groups at or above 5.0, 11 below). The effect of the wrapper on S, C and the fill counts of a real night is unmeasured. The field lists of 2.1 and 2.2 were checked against the text of ANALYSIS-SPEC 6.2 and ROLE1-TRUTH-SPEC as they stand uncommitted in the working tree at this revision, not against code; `labels_<kHz>.json`, the adapter keyed directory on replay output and
  `scheduler.load_keyed` on replay output were not exercised; the numbers use a hand-written adapter (`mk_keyed.py`) on development group sets.
- The solver cost on a registered night is a range, 0.4 to 1.2 s per live group, from one 579-group span and one 77-group ACELP-rich slice with other jobs sharing the machine; the pitch stage failed on the 77-group slice (FC14) and whether it fails on registered spans is not known. Whether solver outputs of a group depend on the span it is solved in was not tested (the span rule of 7.1 fixes the span). The solver
  chain runs under another interpreter (Python 3.13, numpy 2.5.3) than the generator; cross-machine identity of its output is not claimed.
- The import closure was observed on development runs (FC17) and is enforced by a run-time check (B14, UT22); a registered run that loads another repo file stops the build, it is not covered in advance. The invariance of the wrapper (FC18) rests on two perturbation runs of one span.
- No one listened. Whether an honest listener rejects FLOOR(S) and FLOOR(R), prefers REF to S_dev, and calls identical clips alike is untested; the listener models behind the gate probabilities (11.2, FC11) are assumptions, and G2 (4, 1) and the 7-of-8 and one-pair gates are statements about those models.
- Whether the owner finds the dev panel representative of the broadcast, and whether the floor's level offset (FC13: -13.8 dB on S; -8.1 dB on S_dev) is a usable cue, is untested (13.3, L3, L5).
- The estimator was run on dev data only; its behaviour on the registered music, and its quietness (FC5), may differ. The E call of 4.2 reproduces the arguments of the reference prototype; it was not compared with a run of the estimator's own command line.
- Cross-machine bit identity of the decoder and the estimator is not claimed; same-machine decode was repeated and bit-identical (FC12).
- Feasibility of the order constraints of 9.4 was shown for the eight structures of FC11 (three to six programmes, N = 10, 13 and 20); seven or eight programmes and N between 10 and 20 with six programmes were not tried. Whether the ranking of 6.4 buries C-informative windows (fill_slots >= 12 but gap_words < 60) on a real programme is unknown; 6.8 uses the chosen windows only.
- The M1 conditions on programme counts and families are evaluated by ANALYSIS-SPEC 4.9, not here; this spec only guarantees that a present label family is listened (6.5) when it has a selectable window.
- N_C_MIN = N_EX = 20 makes the conceal-only half under-sampled in most structures (FC19); how many informative excerpts a registered night gives is unknown, and the rule is applied as decided (L1) with its cost in Appendix E. The follow-up
  panel (5.3) is 9 windows heard nowhere before and one heard in the pilot; the supply of the four development streams does not allow ten. The N3 sample of FC19 is taken over a whole development span, not over excerpt windows, and
  `listen.n3_solved_sample` has never been produced by a generator. The git commands of B16 part d (first-parent history, `-G` on the diff of this file) are specified here and were not run on a history that holds an amendment (13.1 item 5 does
  so on a synthetic one). The keys fields and mixed_rx were checked on one merged pair (Dec 4, 6140 kHz, speech content, one mixed-receiver group).
- The sibling specs and the interface contract are uncommitted working-tree text, revised in parallel at this stage; the A2 sentence and the Departures rows were read from ANALYSIS-SPEC 4.9 and 8.5 as they stood during this revision, and the
  statements about ROLE1-TRUTH-SPEC (3.1, 3.12, 6.9) as they stood at its start; every statement about them is by section number and needs a second pass when they are frozen.

## 17. Amendments

None. A numbered amendment is a paragraph here with its number, date, the failing build check or the pilot answers it rests on (id or sha256), the old and the new value of each changed constant, and the sentences "no registered excerpt has been rendered" and "listen-manifest.json has not been committed" where 13.3 requires them. Rules: 7.5 and 13.3. The requests A-1 to A-8 (with the hyphen) are not amendments of this spec: they are requests against the frozen protocol and plan, listed in the Departures table of ANALYSIS-SPEC 8.5 (Appendix E names this spec's rows). The change that rule RE makes to the trial structure of plan section 8 is not an amendment of this
spec: it is the plan amendment request A-4, drafted in Appendix F (L2), and until the owner approves it the pending table lists it.

## Appendix A. Owner sheet (text sent with each kit, a separate file, never inside the zip)

You will hear T / 2 pairs per sitting (20 to 26, the number is on the cover note; 25 in a typical session of 20 excerpts), two sittings. In each pair the first clip plays, then the second; both are about 10
seconds of broadcast music. Say which sounds better as music coming from a radio: first, second, or tie (you cannot tell,
or they are equally good). Some pairs are two copies of the same clip; some pairs are clearly broken on purpose. Answer
each pair on its own. You may replay a pair as often as you like; your first answer stands.

Set the volume once at the start of a sitting and leave it. Use the same headphones or speakers for both sittings. Do not
open the key file, the kit's metadata or any analysis tool until your answers are saved and committed. If a pair could
not be judged (interruption, wrong file), answer `void` and write the reason in the note column; a void without a note makes the file incomplete. Write your answers in answers-<session>.csv with the header
`trial,sitting,answer,saved_utc,note`, one line per pair, in the first line of each sitting write what you used to
listen and whether the volume was fixed. Do not edit the answers after the file is committed.

## Appendix B. key.json (sealed until the answers are committed)

```
{ "session", "salt", "seed", "attempt", "panel_list": "5.1" | "5.3", "panel_fresh": 10 | 9, "spec_sha256", "selection_sha256", "order_sha256", "replay_report_sha256": {block_id/kHz: sha256}, "pins": {...}, "interpreters": {...},
  "policy": {"shipped": true, "config": "Config() gate v3 role1_gain auto", "m8_rule": true, "wrapper_sha256", "v3_model_sha256", "solver_wall_s"},
  "excerpts": [ {id, block_id, frequency_khz, programme_index, programme_start_utc, c0, c_origin, statuses, gap_words, fill_slots, fill_m8lo, solved_slots: {2, 3}, eligible_slots: {2, 3},
                 m8lo_removed_fill, m8lo_removed_solved: {2, 3}, padded_groups, mixed_receiver, other_e8_f7, rank, flo_index, replaced_for, c_tested, null_c, e_gain, l_s_db, l_e_db} ],
  "panel":    [ {id, source, source_sha256, start_group, q_r, panel_index, heard_before} ],
  "trials":   [ {trial, sitting, position, kind, excerpt_or_panel_id, programme, clip1_arm, clip2_arm, ref_first,
                 null, clip_serials: [k1, k2], dither_redraws: [r1, r2]} ] }
```

## Appendix C. listen-result.json (scorer output, deterministic)

```
{ "status": "INCOMPLETE" | "DISCARD" | "VALID", "reason", "key_sha256", "order_sha256", "selection_sha256", "answers_sha256", "attempt", "voids": {total, by_kind},
  "validity": {"G1": {n1, c1, vfs, vfr, pass}, "G2": {ref, sdev, tie, pass}, "G3": {n_id, pref, g3_max, pass}, "null_pairs": {n, pref}},
  "r_hat": {value, upper95, null_value},
  "programmes": [ {block_id, frequency_khz, programme_start_utc, label, minutes, thin, c_tested, n_excerpts,
                   "C": {verdict, n, shipped, alt, tie, null_trials, p_noise_fail},
                   "E": {verdict, n, shipped, alt, tie, trials_te, split_pairs, p_noise_fail}, halves: "BOTH" | "E_ONLY" | "NEITHER", programme_verdict,
                   fill_slots, fill_m8lo, solved_slots, eligible_slots, m8lo_removed_fill, m8lo_removed_solved: {2, 3}, padded_groups, mixed_receiver, other_e8_f7, null_by_construction} ],
  "alt_preferences": [ {trial, sitting, position, excerpt, block_id, frequency_khz, programme_start_utc, alternative, c0,
                        statuses, gap_words, fill_slots, solved_slots, fill_m8lo, m8lo_removed_fill, m8lo_removed_solved, padded_groups, mixed_receiver, e_gain, l_s_db, l_e_db} ],
  "condition2_listen": "NOT_MEASURED" | "FAIL" | "PASS", "condition2_detail" (the text of 11.6, for example "NOT_MEASURED (conceal-only half under-sampled: n informative of N_C_MIN)"), "n_info", "n_c_min",
  "n3_solved_sample": {solved, eligible}, "panel": {list, panel_fresh, label}, "session_line", "listener_statement", "supplementary", "programmes_listened": {k, K}, "halves_count": {both, e_only, neither},
  "families": {...}, "unused": [ {key, reason} ], "refused": [ {block_id, frequency_khz, reasons} ], "qualifiers": [...], "total_excerpts",
  "frequencies": [ {frequency_khz, blocks_measured: {n, m}, music_qualified: {n, m}, mixed_receiver_all: [{block_id, mixed_receiver, complete_in}], rr_result, rr_sentence} ], "strata": {s1_m8hi, s1_idle, s1_m8lo},
  "position_bias": {first_share_among_non_tie} }
```

## Appendix D. File layout

Tracked: `examples/dec05/m1-capture/LISTEN-SESSION-SPEC.md` (this file), later `listen_session.py`, the wrapper `receiver_m8.py` (orchestrator, ANALYSIS-SPEC 3.12),
`tests/test_listen_session.py`, and under `examples/dec05/m1-capture/results/listen/`: `listen-manifest.json`, `custody.json` (sha256 of selection.json, key.json and the kit zips, `order_sha256`, the
`rebuilds` and `follow_up_reason` records; before the sittings), `answers-<session>.csv`, `listen-result.json`, and `selection.json` and `key.json` (after a VALID scoring only; after a DISCARD or an INCOMPLETE session only
once the follow-up is scored or the owner closes the record, 9.7). `trial-order.json` (9.6 step 4; names no arm) is committed with the key hash. Pilot: `results/listen-pilot/answers-pilot.csv`. Fixtures: `results/spec-evidence/listen/`
(index.json, MANIFEST.json). Untracked, never in the repository: `work/listen-m1/<session>/kit/` (clips, zips, sheet) and `work/listen-m1/<session>/_internal/` (selection.json and key before release,
arm arrays, span decodes, metrics). Dry-run products: `work/listen-m1-dry/`. results/session/session-manifest.json is the capture session's file (ANALYSIS-SPEC 4.9) and is not written by this spec; the committed generator files are named in Appendix F (F.6).

## Appendix E. Pending decisions

The only list. Every item is applied above with the recommended option, marked at its first use as [PENDING DECISION <id>: owner|Mythos|both] (contract C-13); a frozen spec has these tables empty. Ids L1-L13 are pending decisions of this
spec (level rules are LR0-LR3, tests UT1-UT24, build checks B1-B18, feasibility checks FC1-FC19). The second table holds the ids that this spec uses and that belong to ANALYSIS-SPEC.md or ROLE1-TRUTH-SPEC.md, or, for X5 and X6, to this spec. The last
column says which other decisions an answer depends on.

| id | who | question | recommendation (applied) | cost of each option | depends on |
|---|---|---|---|---|---|
| L1 | both | The conceal-only half on transform music, where S and C have the same keep mask nearly everywhere (dev0448 TCX-heavy programme: 0 of 257 eligible windows with fill_slots >= 12): (a) drop the T-C trials of programmes without enough informative windows and give them to E, (b) draw T-C excerpts from lower transform-share windows, (c) keep the half as a reported null | (a): C_TESTED needs 3 excerpts with fill_slots >= 12, else the programme has no T-C trials and the primary trial of each excerpt is a T-E (6.8); and the conceal-only half needs N_C_MIN = 20 informative excerpts for a verdict: fewer reads NOT_MEASURED (conceal-only half under-sampled: n informative of N_C_MIN), the verdicts of both halves printed beside it (6.8, 11.6) | (a) the C half is untested on pure-transform programmes (printed C_NOT_TESTED) and the E half grows by the excerpts of those programmes; (b) the C half is tested on more speech-like windows, not the music the capture is about, and the selection rule gets a second threshold; (c) listening time that can only give null or noise pairs, and the programme still reads PASS; N_C_MIN = 20 (the protocol 6 count, applied) against a lower value or none: with 20 the condition line reads PASS or FAIL only if all 20 excerpts are non-null, non-void T-C trials of C_TESTED programmes (best case by structure, FC19: A and E 20, B 13, C 6, D 0, H 9; one null pair or one void already gives 19), so on TCX- and HQ-heavy music condition 2 will often read NOT_MEASURED while the E half is still measured and printed beside it; a lower N_C_MIN (for example 12) would be a departure from the protocol 6 count for the C half only (A-3) and lets a conceal-only half of 12 excerpts decide; the precedence applied is NOT_MEASURED over a FAIL of the E half on the condition line only, every programme verdict and every listed preference is printed beside it, so no FAIL is hidden, and the alternative lets a measured FAIL stand whatever N_C_MIN says | L2 (the E half takes the trials); X3 (fill_slots count M8-usable groups only); L9 (the 20-excerpt minimum); Departures row L1 = A-3 |
| L2 | owner | Size of the shipped-versus-estimator-alone half now that the estimator is retired as an M1 gap fill (protocol section 4 as amended at da5538d3; protocol section 2 text unchanged; Mythos Q5: about 8 to 10 trials, 20-excerpt minimum kept) | (a) rule RE: every excerpt one primary trial, extra T-E trials bring the E half to about 10 (E_TARGET = 10, RE_MIN = 2), trials = N + n_x + 20 = 40 to 52 at N = 20; drafted as a plan amendment (Appendix F) | (a) 40 to 52 trials, two sittings of 20 to 26 (about 8 to 11 minutes each); the E half has 2 to 4 excerpts per C_TESTED programme (power 0.70 to 0.87 against a strong preference, 0.45 to 0.60 against a weak one at n = 2 to 4, FC8) and every excerpt of a C_NOT_TESTED programme (up to 8), 10 to 20 trials in all, and needs the numbered plan amendment A-4; (b) the literal plan: every excerpt twice, 2 N + 20 = 60 trials, two sittings of 30 (about 13 minutes each), the E half has every excerpt (20 to 40 of the 40 test trials are shipped-versus-estimator, 20 where every programme is C_TESTED, 40 where none is), no plan amendment, 2 to 4 more minutes per sitting, session false-fail 0.78 against 0.70 at noise 0.10 (FC8), and a split pair of E trials of one excerpt counted as a tie (11.3); (c) drop the E half: N + 20 = 40 trials at most, no estimator pins, no LR1, but the excerpts of a C_NOT_TESTED programme then have no test trial at all (the programme reads NOT_MEASURED, and on TCX- or HQ-heavy music where no programme is C_TESTED the session measures nothing about conceal-only or estimator-alone, so (c) needs L1 option (b) to be of use) and protocol section 2 would need a numbered amendment | L1; the plan amendment of Appendix F; X6 (the unit is the excerpt); L7 |
| L3 | both | Is the development-panel hidden reference and floor an accepted substitute for a broadcast reference (protocol section 2), the registered broadcast having no truth? | option A (5) | A: validity only, not the broadcast content, the listener may find the panel easier or harder; B (broadcast truth) does not exist and cannot be a freeze dependency; C (none) violates protocol section 2 | L5 (the pilot uses the panel) |
| L4 | both | One informed listener (the owner, who knows the policy and the hypotheses), or a second listener, or additional catch trials? | single listener, aware of the hypotheses, never called blind; a second listener who does not know the arms only as an owner decision, never recruited by an agent, scored separately (0.1, 11.8) | second listener: one more person-hour, may disagree, reported beside, never pooled; more catch trials: longer sittings and a lower gate pass probability on assumed models; single informed listener: arm identity is audible (12), the result is that listener's only | L11 (a second listener is a follow-up) |
| L5 | owner | The pilot sitting on the development panel and the one-time numbered amendment of G1, G2, G3_MAX, Q_S, Q_R, TOL (13.3); the type of floor (frame-loss floors, applied, against a noise or low-pass floor, whose level and spectral cue differ and which the pilot cannot compare); and the value of G2, a sanity line at (4, 1) | pilot after the freeze, before listen-manifest.json and before any registered render; one amendment (B16 part d); frame-loss floors with Q_R 0.90 and Q_S 0.80; G2 (4, 1) | no pilot: the values from assumed models stand (honest pass 0.842, lazy-honest 0.269 with G2 (4, 1)) and a mis-set gate or a trivial floor costs a repeat session; pilot: about 10 minutes of owner time and some familiarity with the development panel (disjoint from the registered one), and the amendment may not be repeated; floor type: frame-loss floors move level (-13.8 dB on S, -8.1 dB on S_dev, FC13) which a listener can use as a cue, a noise floor would be a second kind of defect that needs its own code and pilot; G2 (3, 1) would pass a three-way random listener 0.19 (against 0.08) and raise the honest pass of all gates to 0.869 (from 0.842) | L3; X5 (gate values) |
| L6 | owner | Programme-slot reservation (one used slot per label family present), P_MAX = 6, sitting length (two sittings of 20 to 26 trials, about 8 to 11 minutes each) | as 6.5 and 9.1 | reservation: a short HQ-heavy programme cannot be dropped for a longer TCX-heavy one, at the price of an unused longer programme (allocation-examples.json case A); larger P_MAX: fewer excerpts per programme, thinner verdicts (E halves of 2); longer sittings (more than 20 excerpts): one more trial per excerpt, power at n = 10 0.98 / 0.79 against 0.95 / 0.72 at n = 7 (FC8) | L2 (T); L13 |
| L7 | owner | Aggregation rule tolerance written into the frozen text: n_alt > n_ship (TOL 1, the agreed text of plan section 8) or n_alt >= n_ship + 2 (TOL 2) | TOL = 1 | TOL 1: false fail per half 0.23 at n = 7 and 0.16 at n = 4 (noise 0.10), 0.70 over the six halves of three C_TESTED programmes, every alternative preference counts; TOL 2: 0.035, 0.013 and 0.12, power against a strong true preference 0.86 (n = 7) and 0.62 (n = 4) against 0.95 and 0.87 and against a weak one 0.48 and 0.28 against 0.72 and 0.60, and a departure from the agreed text (FC8) | X6; L2 (n per half) |
| L8 | both | Arm S gated on the full eight-column margin (M8 >= 5.0) for role-1 fill and for the role-2 and role-3 solved words built from it (4.2 item 3), although the pinned receiver code fills on accepted only | gated, by the wrapper (frozen protocol section 7 and contract C-3) | gated: S is the policy as it should ship, the wrapper is a conformance device (B13, UT23) and its code is the orchestrator's; ungated: S plays role-1 bytes the protocol does not license in M8LO groups (11 of 506 Dec-4 S1 groups, ANALYSIS-SPEC A6) and role-2 and role-3 words that rest on them | X3; A14 (what accepted means) |
| L9 | owner | A listening session with fewer than 20 excerpts: NOT_MEASURED (protocol-literal) or a numbered protocol amendment admitting 12 to 19 | NOT_MEASURED; a supplementary session may still be run | literal: short music supply can leave condition 2 unmeasured (FC7); amendment: a smaller listening test than the protocol text says | none |
| L10 | owner | Does condition 3 need a listening session on missing-group PLC and late groups (not covered, section 0)? | no: coverage numbers only | no: nothing of S3, S4, S6, S7 audio is heard; yes: a second kit type, a new selection rule and more trials, by numbered amendment | Departures row L10 = A-8 |
| L11 | owner | Disposition of a FAIL and of a DISCARD (11.8, 9.7): at most one follow-up, reason written before it is run, none for a failed validity gate without an owner decision | FAIL stands; one follow-up in all, a new full session under a new SALT and new excerpts, key and selection withheld after a DISCARD or an INCOMPLETE session and published after a VALID scoring whatever its verdict | re-listening to the listed preferences (rejected: an undefined post-data action that could overturn or manufacture a verdict); unlimited repeats (rejected: the first PASS wins); a repeat on the same excerpts (rejected: the listener has seen the key, so it measures memory); no follow-up after a failed validity gate: a coarse listener is not re-run unless the owner says so | L4; L5; X5 |
| L12 | Mythos | Level-match E to S per excerpt (LR1)? | match | match: one hidden step on one arm, S loses more often (stricter for S); none: E is about 11 dB quieter in 92 % of dev windows and the E half becomes easy to pass | L2 (an E half exists) |
| L13 | owner | One listening session over all registered blocks (2.3) or one per capture night? | one session over all registered blocks, programmes never pooled across blocks or frequencies | per night: each session needs 20 excerpts and one night's supply is probably short (FC7); one session: nights are pooled only in the excerpt count | A2 (session-manifest.json) |

Ids of the sibling specs and ids that belong to this spec but are shared (second table): the question and the recommendation are those of ANALYSIS-SPEC.md (Pending decisions table) unless the row says LISTEN.

| id | who | question | recommendation (applied) | cost of each option | depends on |
|---|---|---|---|---|---|
| A1 | owner | Admission cutoff: the literal t_ref + D or t_ref + D - 0.5 s (ANALYSIS-SPEC) | literal D, cutoff t_ref + 4000 ms (D_MS = 4000, LAMBDA_MS = 0, read from report.json, 2.2) | literal: a group whose last phase arrives in the last 0.5 s counts as keyed in time, so the excerpt set can contain groups a live receiver might miss; the margin: counts them late and lowers S1, which changes which windows are eligible | none |
| A2 | owner | Which blocks enter the M1 aggregate; the definition of a session and a night and of cross-block aggregation (ANALYSIS-SPEC 4.9); the consequence of a frequency-block with valid=false or partial=true; the per-frequency reading of the condition 5 counts | session-manifest.json lists every committed block; listen-manifest.json lists a subset with every omission and its reason (2.3); a frequency-block with valid=false or partial=true is listed NOT MEASURED and contributes nothing, the other blocks of the frequency are summed and the frequency line states n of m blocks measured (the sentence of the interface paragraph) | other definitions change the nights count and which blocks pool; leaving a block out after its numbers are seen is post-data selection (refused) | L13 |
| A4 | Mythos | Honest wording of the music rows (ANALYSIS-SPEC 4.4) | the label with N of M music windows qualified in the same cell (6.1, 11.6) | any other wording changes no number; a headline without the caveat would overstate reception of music | none |
| A5 | both | Does the 0.17 percent sealed-TEST bound of protocol 7 transfer to the live gate (rule LA)? (ANALYSIS-SPEC 3.6; merged with ROLE1-TRUTH-SPEC R4) | no: outputs carry the C-10 sentence verbatim (12), which says the bound was measured with the batch harness and that no bound is claimed for the live gate until a registered capture measures its own error rate; on the live causal context 3 of 552 merged groups differ in key, a different comparison from the 1 of 757 same-input comparison | the alternative, quoting 0.17 percent for the live gate, would claim an error bound for a decision function that was not measured (it differs on 1 of 757 development groups with the same inputs and on 3 of 552 on the live causal context); the recommendation costs the headline of protocol 7 | A14; Departures row A5 = A-1 |
| A14 | owner | Live accept rule: top candidate only, isolated per-candidate audit, no fallback (rule LA) | LA; groups where only an alternative passes are a separate reported rescue line, never accepted and never used (2.1, 4.2 item 3) | LA costs 0 of 757 accepts on Dec-4 and keeps the key the margin was measured on; fallback would accept an alternative whose margin belongs to another key | A5 (ANALYSIS-SPEC) |
| A15 | owner | May a frequency-block that stopped partial at the 3 h wall (ANALYSIS-SPEC 6.4) be re-analysed, how often, and may the second report replace the first | once, on an otherwise idle machine, and only if partial=true is the only failure of its report; both reports are published and the second never replaces the first (aggregate_blocks reads the first only and prints the second as a supplementary line, ANALYSIS-SPEC 4.9 item 8); a second run that finishes must hash-match the first run on every frequency the first finished; this generator reads exactly the report named by report_sha256 in session-manifest.json (2.3), so a second report enters nothing here | no re-run: a partial frequency-block stays NOT MEASURED, and a wall-clock event that depends on machine load costs that block's numbers for the frequency; one re-run: a number of the second run is published but counted nowhere (here included) unless the owner amends; letting the second replace the first would repair a load-dependent event after the numbers were seen (post-data selection) and needs a numbered amendment | A2, A7 (ANALYSIS-SPEC) |
| X1 | owner | Who owns the plan and protocol deliverables no spec covers (ANALYSIS-SPEC 0.6): the protocol 7 role-0 codec-gate audit, the condition-1 count of slots with no named rule, the role-0-as-hidden truth runner, and the protocol 3 3-point clause (a reported metric, not a gate) | ROLE1-TRUTH-SPEC 4.5 for the role-0 codec gate (report only); the other three stage-2 pieces of the orchestrator, the 3-point clause as a report line that reads not measured when no estimator-alone number exists | new code and tests; without an owner the M1 report lacks a protocol 7 deliverable, two plan rows and a protocol 3 metric line. The ROLE1 4.5 gate is zero by construction among accepted groups (they passed the isolated audit), so the informative line is the audit failures by codec family; whether that satisfies the protocol 7 sentence run as an audit is part of this decision | none |
| X2 | Mythos | Reading of hidden-role commits among keyed groups in protocol 3 when role 2 and role 3 words are solved by v3 | the committer is off (N3_committer = 0); N3_solved is not measured by the replay and is reported only as a sample over the excerpt windows that have a kit, n solved of n eligible slots, outside every coverage sum, key listen.n3_solved_sample in the session line only (6.7, 11.6) | no compute here; a stronger reading would need the hidden solver in the replay | none |
| X3 | both | Scope of the M8 gate: role-1 fill only, or also the role-2 and role-3 SOLVED slots built from it | both (rule RF; FC18 shows role 3 rests on the role-1 bytes too) | more slots concealed in M8LO groups (11 of 506 Dec-4 groups); if only role 1 is gated, B13 and UT23 fail | L8; R5 (ROLE1-TRUTH-SPEC) |
| X4 | owner | Does the ROLE1 read-out rule RR change the shipped policy or arm S (contract C-8) | RR is a report sentence only; arm S keeps role-1 fill in M8-usable groups and the session line prints rr_result and rr_sentence beside the frequency (4.2 item 5, 11.6) | the Dec-4 merged row would fire RR1 while this session measures fill on; the alternative builds S with fill off and runs the ROLE1 audit before the kit | R3 (ROLE1-TRUTH-SPEC) |
| X5 | owner | LISTEN: G1 and G3 relax the literal wording of protocol 2 and plan 8 (every floor trial rejected, every identical pair a tie); G2 as a sanity line (11.2) | G1 7 of 8 with 3 per kind, G3 at most one preferred pair of six, G2 (4, 1) as a sanity line; the literal alternative stated with its cost | literal (8 of 8, 0 of 6): honest listener passes G1 x G3 0.475 instead of 0.902 and all gates 0.443 instead of 0.842; tolerances: a floor miss or one preferred identical pair is excused, so a slightly coarse listener can pass (G1 passes a coin-flipper 0.035) | L5; L11 |
| X6 | owner | LISTEN: aggregate per excerpt (both E trials of an excerpt must agree) or per trial | per excerpt, by construction (one trial per excerpt and alternative, 9.1); a split pair under the literal structure (Appendix F) is a tie and is listed | per trial: an excerpt with two trials counts twice, which doubles its weight and the dependence the exact sums ignore; per excerpt: fewer units, so a half has n of 1 to 7 | L7; L2 |
| X7 | owner | Disk and schedule (contract C-11) | the generator refuses to start below 15 GB free; span decodes are temporary memory-mapped files; the analysis runs after the recorders of later blocks stopped; pack night 1 before the night-2 analysis | without it the disk can fill during a night-2 recording; the schedule costs a packing step between the nights | A7 (ANALYSIS-SPEC) |

Departures from frozen text. The table Departures from frozen text of ANALYSIS-SPEC 8.5 holds one row per applied option that departs from a frozen sentence of docs/M1-protocol-2026-12-05.md or docs/M1-capture-plan-2026-12-05.md, with the
frozen sentence quoted, and gives each an amendment request number; the rows of this spec are A5 = A-1, A14 = A-2, L1 = A-3, L2 = A-4, L3 = A-5, X5 = A-6, L4 = A-7 and L10 = A-8. X3 is conformance with protocol 7 (a dated receiver change, no
amendment) and the other pending rows are spec-level choices; every request A-k is committed before any registered block is opened, and no protocol or plan file is edited by this spec. The requests A-1 to A-8 (with the hyphen) are
requests against the frozen text, Amendment 1 of section 17 is an amendment of this spec (the gate values after the pilot), and pending ids carry no hyphen. Refusal ids are written refusal R1 to refusal R11, check ids check C1 to check C13, contract items
C-1 to C-13 with the hyphen, and arrival tiers tier A1, tier A2, tier A3 (ANALYSIS-SPEC 0.7), so a bare R or A followed by a number without hyphen, such as A5, is a pending decision.

## Appendix F. Draft of the plan amendment for the size of the estimator half (L2)

Status: a DRAFT of a numbered amendment request for docs/M1-capture-plan-2026-12-05.md section 8. The frozen protocol text (section 2: the shipped policy against the simple alternatives) is not touched and this spec does not edit the plan. The rule RE of
9.1 is applied in this spec with the recommended option; until the owner approves the amendment the decision is open (L2). It is request A-4 of the Departures table of ANALYSIS-SPEC 8.5, committed before any registered block is opened, and not a numbered amendment of section 17. If the owner declines, section F.4 describes the structure that replaces 9.1, and this spec is revised
before the freeze commit. Mythos Q5 (docs/consult/mythos-specs-reply-2026-12-05.md): keep the estimator half, cut it to about 8 to 10 trials, recompute the trial budget and power, keep the 20-excerpt minimum of protocol 6.

F.1 What the plan says (section 8, Format and Size): "Every excerpt appears twice: shipped vs conceal-only, shipped vs estimator-alone." and "40 test trials + about 20 validity and identical trials = about 60 trials x about 25 s = about 25 min, in two sittings".

F.2 Proposed text. "Every excerpt has one primary trial: shipped versus conceal-only if its programme has at least 3 excerpts in which the two arms differ (C_TESTED), shipped versus estimator-alone otherwise. Further shipped-versus-estimator-alone trials bring that half to about 10 trials in all
(at least 2 in every C_TESTED programme, taken from the excerpts with the worst gaps, in round-robin over the programmes until 10). An excerpt never has two trials of the same pair. The 20-excerpt minimum of protocol 6 counts excerpts, not trials, and stands. About 20 validity and identical trials stay.
Size: N + n_x + 20 trials, 40 to 52 at 20 excerpts, in two sittings of 20 to 26 trials (about 17 to 22 minutes in all)." The rules are 9.1 (counts), 9.4 (construction) and 11.3 (aggregation per excerpt).

F.3 Trial budget and power (FC8, FC11; the unit is the excerpt, TOL = 1, ties ignored). Trials by structure at N = 20: three C_TESTED programmes of 7, 7, 6 excerpts 50 (C halves 7, 7, 6, E halves 4, 3, 3); one C_NOT_TESTED programme 44; two 42; none 40; six C_TESTED programmes of 3 to 4 excerpts 52 (E halves 2 each); the literal plan 60.
Power of an E half against one alternative (strong: preferred in half the excerpts against 5 %; weak: 30 % against 10 %): n = 2: 0.70 and 0.45; n = 3: 0.80 and 0.54; n = 4: 0.87 and 0.60; n = 7: 0.95 and 0.72. False fail of an E half of a listener with 5 % noise each way: n = 2: 0.0925; n = 3: 0.129; n = 4: 0.160; n = 7: 0.229. Session-level false fail at noise 0.10 over all halves: 0.70 (three C_TESTED programmes, E 4, 3, 3), 0.64 (one C_NOT_TESTED),
0.57 (two), 0.53 (none), 0.77 (six C_TESTED programmes of 3 to 4, E 2 each), against 0.78 for the literal plan with every excerpt twice and C 7, 7, 6, E 7, 7, 6. An E half of 2 excerpts has little power (0.70 and 0.45): the n of every half is printed in the session line (11.6) and the verdict is not suppressed.

F.4 The literal alternative (if the amendment is declined). Every excerpt appears twice: T-C and T-E if its programme is C_TESTED, T-E and T-E2 (the same S and E clips, reversed presentation order, independent dither) otherwise; 2 N + 20 = 60 trials in two sittings of 30 (about 13 minutes each at 25 s per trial); T-E2 is the a-arm S kind with a reversed ref_first
relative to the T-E of its excerpt. Aggregation per excerpt then needs a pair rule: an excerpt with two E trials counts as an alternative preference when both are `b`, as a shipped preference when both are `a`, and as a tie otherwise; a split pair is listed (11.3). The sections that change are 9.1, 9.4 (creation order, sitting counters, positions), 11.3, 11.4,
B10, UT10, UT12, FC8, FC11 and the session line; the FC8 numbers for that structure are the "stage-1b structure" rows of 15 (C 7, 7, 6 and E 7, 7, 6 as trials: 0.78 at noise 0.10 under TOL 1).

F.5 Form. The owner approves F.2 or F.4 before the freeze commit; the approved text is written into the plan as its numbered amendment by the owner, the pending row L2 is removed, and this spec is revised to the chosen structure in the same commit.

F.6 Files of plan section 8 (stage-1d decision D3-11; contract check G17). Plan section 8 names the answers CSV as what a session commits. The amendment adds: "Of the files of a listening session the answers CSV (answers-<session>.csv) is the
only one that holds listener answers (the pilot has its own answers file, committed once before Amendment 1 of the spec); the scorer's listen-result.json is computed from it and the key and holds no input of its own. The files committed
by the generator before the sittings are listed by name and contain no audio and no listener answers: results/listen/listen-manifest.json, results/listen/custody.json (sha256 of selection.json, of key.json and of each kit zip, order_sha256 of the
trial order, the spec sha256 and the selection hash from which the SALT is derived, 9.3, and the rebuilds and follow_up_reason records) and results/listen/trial-order.json (it names no arm). key.json and selection.json are committed after a VALID
scoring only (9.7). No clip is ever committed." This is part of request A-4.
