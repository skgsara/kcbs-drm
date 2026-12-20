# Documents in docs/

This page lists every file in `docs/` and `docs/consult/`, with one line on what each holds and its status. It was
written on 2026-12-11 by the readability pass and is kept up to date. Terms are defined in the
[glossary](glossary.md). The front page of the repository is [`../README.md`](../README.md).

## Read these first

1. [`../README.md`](../README.md): what the project is, where it stands and how to find things.
2. [`roadmap.md`](roadmap.md): the plan, the quality bar for each kind of content, and the status table of
   [milestone M1](glossary.md#m1), the bar for shipping the music path.
3. [`M1-registered-report-2026-12-11.md`](M1-registered-report-2026-12-11.md): the M1 result (section 1 is the
   summary, section 10 the decisions).
4. [`owner-decisions-2026-12-11.md`](owner-decisions-2026-12-11.md),
   [`owner-decisions-2026-12-13.md`](owner-decisions-2026-12-13.md), and
   [`owner-decisions-l2-2026-12-13.md`](owner-decisions-l2-2026-12-13.md): the owner's decisions on the M1 report,
   licences, the order of work, and the confirmed L1 and L2 upstream specifications.
5. The [next-session brief for maintainer outreach](next-session-outreach-2026-12-20.md) records the 2026-12-20 UTC
   decisions (keep OpenWebRX+ indicator polarity and `kcbs-dream` limits unchanged; start outreach one by one under D8
   with KiwiSDR and DecDRM before extra local host integration; defer milestone M1 follow-up). The
   [owner confirmed offline Dream demodulation](owner-decisions-dream-2026-12-20.md) at `021ee37`
   ([brief](next-session-dream-2026-12-14.md), [README](../upstream/kcbs-dream/README.md)).
   The [owner accepted step 8](owner-decisions-step8-2026-12-14.md) at `41af022`.
   The [six local proposals](upstream-proposal-checks.md) passed independent review.
   Nothing has been sent. Each contact needs separate owner approval under D8.
   The [owner accepted step 7](owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.
   The [adapter checks](upstream-adapter-checks.md) give the host revisions, licences and test limits.
6. The [step 6 confirmation](owner-decisions-step6-2026-12-14.md) covers the [command-line receiver](../upstream/kcbsd/README.md)
   and the [Enhanced Voice Services (EVS) wrapper](../upstream/evs-plugin/README.md). The step 6 merge is `3bb0208`.
   The [upstream preparation brief](next-session-upstream-prep-2026-12-11.md) lists the files that must stay unchanged
   and the setup steps for a fresh container.

## Status words

- current: kept up to date; describes the present state.
- record: a dated record of one session, decision, consult, protocol, plan, specification, review or result. It is
  correct as a record of its date and is not edited afterwards. A record can still be the latest word on its subject;
  the M1 report is an example.
- superseded: replaced by a later page, named in the table. Read the later page instead. A superseded page is still a
  dated record and is not edited.

Records are not edited afterwards. The brief of 2026-12-11
([`next-session-upstream-prep-2026-12-11.md`](next-session-upstream-prep-2026-12-11.md), "Do not change") allows one
exception: a short status line at the top, marked with the date it was added, where a reader would otherwise be misled.
`next-session-2026-12-11.md`, `next-session-readability-2026-12-11.md` and `readability-review-2026-12-11.md` have one,
and so do `next-session-upstream-prep-2026-12-11.md`, `next-session-upstream-prep-2026-12-13.md`,
`next-session-libkcbs-core-2026-12-13.md` and `next-session-libkcbs-keys-2026-12-13.md`. Some records are
hash-pinned: the M1 report's provenance table (section 11) holds the sha256 of the M1 protocol, the capture plan, the
amendments and the owner decisions of 2026-12-06. Records cite each other by path, so none is renamed or moved. This
index is where their status is kept.

## Plan, status and briefs

| File | Date | Status | What it holds |
|---|---|---|---|
| [`roadmap.md`](roadmap.md) | kept up to date | current | The top-level plan: the goal, the companion documents, the M1 status table as of 2026-12-11, the quality bar for each kind of content, and the remaining work. |
| [`next-session-outreach-2026-12-20.md`](next-session-outreach-2026-12-20.md) | 2026-12-20 UTC | current | Records the 2026-12-20 UTC decisions (OpenWebRX+ indicator polarity, `kcbs-dream` limits, outreach before extra offline host work, milestone M1 deferred) and gives the Antigravity prompt for one-by-one maintainer outreach under D8 (KiwiSDR, then DecDRM). |
| [`owner-decisions-dream-2026-12-20.md`](owner-decisions-dream-2026-12-20.md) | 2026-12-20 UTC | record | The owner confirmed offline Dream demodulation at `021ee37` (`KCBS_ENABLE_KEYS=0`, codec-free, independent round-2 audit accepted). All six proposals remain unsent under D8. |
| [`next-session-dream-2026-12-14.md`](next-session-dream-2026-12-14.md) | 2026-12-14 UTC | superseded by `next-session-outreach-2026-12-20.md` | Brief for building and verifying a local Dream demodulator for `kcbs-receiver` with offline in-phase and quadrature samples (keys and codecs disabled, no maintainer contact). Completed at `021ee37` and confirmed in [owner-decisions-dream-2026-12-20.md](owner-decisions-dream-2026-12-20.md). |
| [`owner-decisions-step8-2026-12-14.md`](owner-decisions-step8-2026-12-14.md) | 2026-12-14 UTC | record | The owner accepted all six local proposals at `41af022`. Each contact still needs separate approval. |
| [`upstream-proposal-checks.md`](upstream-proposal-checks.md) | 2026-12-14 UTC | current | The drafts start with [KiwiSDR](proposals/kiwisdr.md), [DecDRM](proposals/decdrm.md) and [Dream](proposals/dream.md). [OpenWebRX+](proposals/openwebrx-plus.md) and [OnAir](proposals/onair.md) share fourth place. [Original OpenWebRX](proposals/openwebrx.md) comes last. The owner accepted all six. |
| [`next-session-proposals-2026-12-14.md`](next-session-proposals-2026-12-14.md) | 2026-12-14 UTC | record | Step 8 instructions for drafting and checking local proposals. Each contact still needs a separate decision. |
| [`owner-decisions-step7-2026-12-14.md`](owner-decisions-step7-2026-12-14.md) | 2026-12-14 UTC | record | The owner accepted the six local drafts at `b9e2aaa`. The later instruction to merge and push step 7 applies only to this repository. |
| [`upstream-adapter-checks.md`](upstream-adapter-checks.md) | 2026-12-14 UTC | current | Step 7 local drafts for KiwiSDR, DecDRM, Dream, OpenWebRX+, OnAir and original OpenWebRX. Independent checks passed within the stated limits. The owner confirmed step 7. |
| [`next-session-adapters-2026-12-14.md`](next-session-adapters-2026-12-14.md) | 2026-12-14 UTC | superseded by `next-session-proposals-2026-12-14.md` | Step 7 prompt, project goal, road map, host choices, licence checks, local drafts and independent verification. |
| [`owner-decisions-step6-2026-12-14.md`](owner-decisions-step6-2026-12-14.md) | 2026-12-14 UTC | record | The owner confirmed the receiver and EVS wrapper at `ad3fc53`. The later [step 7 record](upstream-adapter-checks.md) lists the host licence decisions. |
| [`next-session-kcbsd-2026-12-13.md`](next-session-kcbsd-2026-12-13.md) | 2026-12-13 | superseded by `next-session-adapters-2026-12-14.md` | The step 6 brief for the command-line receiver and the local EVS wrapper. The [receiver checks](../upstream/kcbsd/PARITY-PROVENANCE.md) and [mock decoder checks](../upstream/evs-plugin/PARITY-PROVENANCE.md) passed. The [owner confirmed step 6](owner-decisions-step6-2026-12-14.md). |
| [`next-session-libkcbs-keys-2026-12-13.md`](next-session-libkcbs-keys-2026-12-13.md) | 2026-12-13 | superseded by `next-session-kcbsd-2026-12-13.md` | The brief for step 5 of the upstream plan (`libkcbs-keys` in C99 under `KCBS_ENABLE_KEYS`, independent verification, and development-group parity; done, confirmed, and merged into `main` at `9484ed6`). |
| [`owner-decisions-l2-2026-12-13.md`](owner-decisions-l2-2026-12-13.md) | 2026-12-13 | record | The owner's Layer L2 decisions of 2026-12-13: confirmation of the Layer L2 spec and vectors (`d2d94c9`, L2 rounds 1 and 2) and all ten section 5.4 defaults, merging to `main`, pushing, and moving step 5 (`libkcbs-keys`) to the next session. |
| [`next-session-libkcbs-core-2026-12-13.md`](next-session-libkcbs-core-2026-12-13.md) | 2026-12-13 | superseded by `next-session-libkcbs-keys-2026-12-13.md` | The brief for step 3 of the upstream plan (`libkcbs-core` in C99 by clean-room agent B and parity against the black-box oracle by agent C; done and merged at `eaf1daf`). |
| [`owner-decisions-2026-12-13.md`](owner-decisions-2026-12-13.md) | 2026-12-13 | record | The owner's decisions of 2026-12-13: simplification of `KCBSD-CLI.md` section 3.3, the option A transcript audit waiver (item 31), confirmation of the L1 specification and all section 5 defaults, and proceeding to step 3 (`libkcbs-core`). |
| [`next-session-upstream-prep-2026-12-13.md`](next-session-upstream-prep-2026-12-13.md) | 2026-12-13 | superseded by `next-session-libkcbs-core-2026-12-13.md` | The brief for finishing step 2 of upstream preparation (rounds 29 and 30, WIP removal and owner spec review): round-28 findings, open review items and verification rules. |
| [`upstream-spec-verification-round28-2026-12-13.md`](upstream-spec-verification-round28-2026-12-13.md) | 2026-12-13 | record | The output of round 28 of the upstream spec verification (commit `24ac13c`), filtered and masked; its must findings were resolved in rounds 29 and 30. |
| [`next-session-upstream-prep-2026-12-11.md`](next-session-upstream-prep-2026-12-11.md) | 2026-12-11 | superseded by `next-session-libkcbs-core-2026-12-13.md` (its rules on reading, "Do not change", checks and fresh container still apply) | The brief for the first upstream-preparation session (spec side of the two-person clean room): the prompt, where the project stands, the road map, what the spec side may read, the "do not change" list, the checks and the fresh-container notes. |
| [`next-session-readability-2026-12-11.md`](next-session-readability-2026-12-11.md) | 2026-12-11 | superseded by `next-session-upstream-prep-2026-12-11.md` | The brief for the readability pass: the prompt, where the project stands, the road map, the "do not change" list, the writing rules and the checks. Its writing rules still apply. |
| [`upstream-prep-plan-draft-2026-12-11.md`](upstream-prep-plan-draft-2026-12-11.md) | 2026-12-11 | current (reviewed by the session; decided by the owner on 2026-12-11) | The plan for the upstream work: where new files go under `upstream/` and their licences, the two-person clean room (M1 report D6) with what no agent reads, verifiers of batches, the owner's answers to five questions on the plan, and eight steps from the onair desk study to a short proposal per host. The name keeps "draft" because other records cite it. |
| [`../upstream/spec/README.md`](../upstream/spec/README.md) | 2026-12-11 to 2026-12-13 | current (L1 accepted rounds 29 and 30, confirmed at `4339b80` with `KCBS-ABI.md` Q1 to Q6 at `fc16e11`; L2 accepted L2 rounds 1 and 2, confirmed on 2026-12-13 at `d639b0f`) | The entry page of the upstream specification and test vectors (steps 2 and 4 of the plan): `libkcbs-core` (`kcbs.h`), `libkcbs-keys` (`kcbs_keys.h`, behind `KCBS_ENABLE_KEYS`), L1 and L2 formats, KCBX (including `TEXT` and L2 `GROUP`), status JSON (`kcbs-status-1` and `kcbs-status-2`), `kcbsd`, `kcbs-receiver`, the EVS plug-in ABI (with optional `kcbs_evs_audit`), the test-harness format, agent A's provenance file, and confirmed L1/L2 defaults. The vectors are in [`../upstream/vectors/`](../upstream/vectors/README.md). |
| [`../upstream/libkcbs-core/README.md`](../upstream/libkcbs-core/README.md) | 2026-12-13 | current (verified by agent C; reviewed and confirmed by the owner on 2026-12-13) | The clean-room C99 implementation of `kcbs.h` (ABI v1, step 3 of the upstream plan), its batch test harness, unit and live ABI tests, [agent B's provenance](../upstream/libkcbs-core/PROVENANCE.md), and [agent C's parity record](../upstream/libkcbs-core/PARITY-PROVENANCE.md). |
| [`../upstream/libkcbs-keys/README.md`](../upstream/libkcbs-keys/README.md) | 2026-12-13 | current (verified by independent verifier; reviewed and confirmed by the owner on 2026-12-13) | The C99 implementation of `kcbs_keys.h` (layer L2 behind `KCBS_ENABLE_KEYS`, step 5 of the upstream plan), `.npz` to `KMTK` converter, unit and synthetic vector tests, [porter provenance](../upstream/libkcbs-keys/PROVENANCE.md), and [parity record](../upstream/libkcbs-keys/PARITY-PROVENANCE.md). |
| [`../upstream/kcbsd/README.md`](../upstream/kcbsd/README.md) | 2026-12-14 UTC | current (confirmed by owner) | Build and run `kcbsd` on dumps and KCBX streams with L1 alone or with L2 enabled. Default builds keep `KCBS_ENABLE_DEMOD=0` (`demod: no`); optional `KCBS_ENABLE_DEMOD=1` enables the offline Dream backend (keys disabled). See the [author record](../upstream/kcbsd/PROVENANCE.md) and [independent checks](../upstream/kcbsd/PARITY-PROVENANCE.md). |
| [`../upstream/kcbs-dream/README.md`](../upstream/kcbs-dream/README.md) | 2026-12-18 UTC | current (confirmed by owner) | Optional local offline Dream 2.3.0 (`7b38ce59`) demodulator for `kcbs-receiver` (`KCBS_ENABLE_KEYS=0`, codec-free, Fastest Fourier Transform in the West 3 (`libfftw3`) only). Verified under the GNU Compiler Collection (GCC) and Clang including full-binary AddressSanitizer and UndefinedBehaviorSanitizer checks, 2026-03-16 recording parity (`210/210`, `267/267`, `2,123/2,123` common units exact, service `A00002`, text checksums not run, 0 frames sent to an audio decoder, no audio quality claim), and OpenWebRX+/OpenWebRX offline checks (ordinary DRM keeps Dream, `pycsdr` workers stubbed, frozen `DrmMetaPanel.setIndicator` maps `0` to `drm-off`; limits on `rx_time_us`, `freq_hz`, and per-epoch `seq`). See [provenance](../upstream/kcbs-dream/PROVENANCE.md), [independent verification](../upstream/kcbs-dream/PARITY-PROVENANCE.md), and [owner confirmation](owner-decisions-dream-2026-12-20.md). |
| [`../upstream/evs-plugin/README.md`](../upstream/evs-plugin/README.md) | 2026-12-14 UTC | current (confirmed by owner) | Build the MIT wrapper locally with a user-supplied decoder. The wrapper stays in this repository under decision D7. See the [author record](../upstream/evs-plugin/PROVENANCE.md) and [independent mock tests](../upstream/evs-plugin/PARITY-PROVENANCE.md). |
| [`next-session-2026-12-11.md`](next-session-2026-12-11.md) | 2026-12-11 | superseded by `next-session-readability-2026-12-11.md` | The brief for the session that wrote the M1 Registered Report: the prompt, the stage 2 and 3 state, the standing of the six conditions, open owner items, and a later correction of two X1a slot counts that had added the two frequencies together (X1a is the condition-1 check against the policy table; see [X1a, X1b, X1c and step 7](glossary.md#x1a-x1b-x1c-and-step-7)). |
| [`next-session-2026-12-06.md`](next-session-2026-12-06.md) | 2026-12-06 | superseded by `next-session-2026-12-11.md` | The brief for building M1 before the freeze: capture block state, stage-2 units and open owner items. Still the reference for the fresh-container rebuild recipe. |
| [`iq-only-roadmap.md`](iq-only-roadmap.md) | 2026-11-30 to 2026-12-05 | record | The research log for the hidden key bytes: the week-1 decision gates (C, A1, A2) and dated result sections from December 1 to the December 5 overnight experiments, newest first, with the music experiments E1 to E3. A companion of `roadmap.md`. |
| [`next-steps-memo-2026-12-01.md`](next-steps-memo-2026-12-01.md) | 2026-12-01 | record | A planning memo from four proposers and verifiers: freeze version 2 of A3.1-T, test its gate on role 0 of the development (DEV) broadcast data, work on the roles 2 and 3 front end first. A3.1-T is a pipeline that recovers hidden bytes of role-1 words coded in TCX20 (transform coded excitation), one of the two modes that the EVS (Enhanced Voice Services) codec uses for music. The other is HQ (high quality); see [TCX20 and HQ](glossary.md#tcx20-and-hq). A plan, not a result. |
| [`gap-strategy-2026-12-05.md`](gap-strategy-2026-12-05.md) | 2026-12-05 | record | A memo on the gap rule: the owner's listen ranked concealment above the estimator, the [per-group key solver](glossary.md#group-text-key-solver) as the live baseline, and the new gap rule "conceal + PLC" (conceal received-unkeyed groups; EVS packet-loss concealment for missing groups). An update the same day records that the estimator was retired as an M1 gap fill. |

## Milestone M1

These six files define M1, record how it was run and record the result. The first four are hash-pinned by the M1
report and are not edited.

| File | Date | Status | What it holds |
|---|---|---|---|
| [`M1-protocol-2026-12-05.md`](M1-protocol-2026-12-05.md) | 2026-12-05 | record (frozen) | The M1 protocol: a live receiver with a 3 to 5 s playout buffer, the policy table (section 1), the six conditions and the key-acceptance checks (section 7). Amendments A-1, A-2 and A-5 to A-8 change some of its sentences (A-3 and A-4 change only the capture plan). Its status line says the registered capture is "not yet run"; the capture was run, and the result is in the M1 report. |
| [`M1-capture-plan-2026-12-05.md`](M1-capture-plan-2026-12-05.md) | 2026-12-05 | record (signed off) | The operational plan for the registered capture: which measurement answers which condition, the capture design, the programme rule, the playout deadline D = 4 s, the listening session. The owner signed off revision 2 on 2026-12-05; the title still says "DRAFT". |
| [`M1-amendments-2026-12-06.md`](M1-amendments-2026-12-06.md) | 2026-12-06 | record | Amendments A-1 to A-8 to the protocol and the capture plan. Each quotes the frozen sentence it replaces. The owner approved all eight ("All recommended"). |
| [`M1-owner-decisions-2026-12-06.md`](M1-owner-decisions-2026-12-06.md) | 2026-12-06 | record | The M1 decisions put to the owner on 2026-12-06 (the amendment requests, other items, go-aheads and defaults) and the answer, "All recommended". |
| [`M1-registered-report-2026-12-11.md`](M1-registered-report-2026-12-11.md) | 2026-12-11 | record (revision 3) | The report of the M1 registered capture: three blocks on 3205 and 6140 kHz, condition by condition. M1 is recorded as not met: condition 2 is `NOT_MEASURED` (estimator-alone half PASS, single listener, aware of the hypotheses; conceal-only half not tested). |
| [`owner-decisions-2026-12-11.md`](owner-decisions-2026-12-11.md) | 2026-12-11 | record | The owner's decisions of 2026-12-11, with the owner's words: licences, the M1 report decisions D1 to D8, the licence grant on the per-group key solver (`scripts/group_text_keys.py`), the readability pass first, and the merge. |

The three analysis specifications of M1 and all registered results are outside `docs/`, in
[`../examples/dec05/m1-capture/`](../examples/dec05/m1-capture/): `ANALYSIS-SPEC.md`, `ROLE1-TRUTH-SPEC.md`,
`LISTEN-SESSION-SPEC.md` and `results/`. That folder is the registered pipeline and is not changed.

## Session handoffs

A handoff is the note a session leaves for the next one. All are records except `iq-only-handoff-2026-11-30.md`, which
is superseded. The table also holds `handoff-review-2026-11-30.md`, our review of the HQ blind-recovery handoff that a
group member sent on November 30. The files are listed in the order they were first committed.

| File | Date | Status | What it holds |
|---|---|---|---|
| [`receiver-handoff-2026-11-28.md`](receiver-handoff-2026-11-28.md) | 2026-11-28 | record | The receiver can verify frame positions on air, but supplying all 60 complete EVS words at an unseen broadcast counter is still open (0 of 60 at counter 43871935; 600 of 600 on the test service EF0201). Sets up the next field test. |
| [`mask-benchmark-handoff-2026-11-30.md`](mask-benchmark-handoff-2026-11-30.md) | 2026-11-30 | record | The four frozen mask methods (frozen at `f79d70f`) scored on development, live, prospective and sealed sets: top-1 accuracy of the params method on 8 sets (0.292 to 0.647), byte-call counts, the state of the sealed sets. |
| [`iq-only-handoff-2026-11-30.md`](iq-only-handoff-2026-11-30.md) | 2026-11-30 | superseded by `handoff-2026-12-01.md` | The November 30 handoff for the I/Q-only work, which decodes from a recording of a receiver's raw in-phase and quadrature (I/Q) signal alone ([I/Q and IQ-only](glossary.md#iq-and-iq-only)): key sweep C closed with no match, A1 needs exact bytes, A2 retired the per-group bit-exact milestone, the review of the HQ handoff. A note near its top says it was superseded on December 1 and to start from the December 1 handoff. |
| [`handoff-review-2026-11-30.md`](handoff-review-2026-11-30.md) | 2026-11-30 | record | Our review of a group member's HQ blind-recovery handoff. Two checks the handoff did not use support its claimed key for group 43752489. Only the 3 fine-gain bits stay open. It is still one group with no ground truth, checked for local uniqueness only. Adds the A3.H line of work: HQ whole-role recovery as an A3 track. |
| [`received-hq-blind-recovery-handoff-2026-11-30.zh.md`](received-hq-blind-recovery-handoff-2026-11-30.zh.md) | 2026-11-30 | record | The handoff a group member sent on 2026-11-30, in Chinese, kept unedited: a five-stage blind pipeline for EVS HQ words under the 43-byte selective-XOR mask. Our review is `handoff-review-2026-11-30.md`. |
| [`handoff-2026-12-01.md`](handoff-2026-12-01.md) | 2026-12-01 | record | The December 1 handoff: the E1 broadcast gate test of A3.1-T version 2 (not the music experiment E1 of December 5) stopped at 1,297 of 2,441 instances, seed scan C closed with a null result, seven decisions waiting on the owner, resume steps, data-hygiene notes. |
| [`handoff-2026-12-02.md`](handoff-2026-12-02.md) | 2026-12-02 | record | A short December 2 receiver handoff: the command to reproduce reception, four recordings with 0 verified 33-octet EVS words, eSTOI (extended short-time objective intelligibility, a speech score from 0 to 1; see [eSTOI and equivalent erasure](glossary.md#estoi-and-equivalent-erasure)) 0.334 and 0.340 against a target of 0.60. |
| [`handoff-2026-12-03.md`](handoff-2026-12-03.md) | 2026-12-03 | record | The per-group key solver recovers `ks[0..15]` for about 94 % of complete groups, so the exact role-0 words can be decoded; speech eSTOI 0.411 / 0.411; no gain for music. Also the reference for rebuilding the keyed-listener environment. |
| [`handoff-2026-12-03-hidden.md`](handoff-2026-12-03-hidden.md) | 2026-12-03 | record | A later December 3 handoff: hidden ACELP (algebraic code-excited linear prediction, the EVS speech coder) fields j0 to j2 (the first three masked bytes of a word; see [j0 to j10](glossary.md#j0-to-j10)) and gain bits recovered from the codec structure; the listener frozen at `a111459` scored eSTOI 0.573 / 0.564 on November 28 speech against 0.411 keyed. |
| [`handoff-2026-12-03-evening.md`](handoff-2026-12-03-evening.md) | 2026-12-03 | record | Capture session 1 and session M gave no evaluation; three carriers share 6100 kHz in Japan; capture amendment 2 (`f701e2b`); the capture runbook and the `venv-rec` environment. |
| [`handoff-2026-12-04.md`](handoff-2026-12-04.md) | 2026-12-04 | record | The live capture test of listener v3 ended with no evaluation; the K=64 and K=256 key-list studies stopped; the HQ beam study; the scheduler merged at `8d8870d`; the KoryoFront streams probe; the data branches. |
| [`handoff-2026-12-05.md`](handoff-2026-12-05.md) | 2026-12-05 | record | A development study (descriptive, decides nothing) with the KCBS-3 stream as a clean reference (KCBS-3 is the third programme of the Korean Central Broadcasting Station, KCBS, and has a public web stream; see [KCBS-3 and the stream programmes](glossary.md#kcbs-3-and-the-stream-programmes)): 885 of 886 accepted validation keys exact, v3's LSF (line spectral frequency) keys agree on 98.3 % of 765 roles, v3 eSTOI 0.699 (JL1EDU) and 0.750 (Edogawa). |
| [`handoff-2026-12-05-overnight.md`](handoff-2026-12-05-overnight.md) | 2026-12-05 | record | Music experiments on development data: E1 eligibility, E2 roles 2 and 3 stopped at 25.1 % truth-in-set at K=64, E3 gap patterns with bursts of up to 187 groups. Descriptive. |
| [`handoff-2026-12-05-evening.md`](handoff-2026-12-05-evening.md) | 2026-12-05 | record | Erasure-aware TCX20 decoding stopped (its best 34.3 % equivalent erasure against 27.6 % for random fill), the E3 estimator hybrid adopted, three options for the next session. The night handoff replaces its gap policy: the estimator was dropped. |
| [`handoff-2026-12-05-night.md`](handoff-2026-12-05-night.md) | 2026-12-05 | record | The KoryoFront licence memo, the keying correction (the per-group key solver keys about 90 % of received groups), the blind re-listen that turned the committer and the estimator off, and the M1 protocol freeze. Merged at `d2b6522`. |
| [`handoff-2026-12-05-m1-build.md`](handoff-2026-12-05-m1-build.md) | 2026-12-05 to 2026-12-07 | record | The working log of the M1 build, continuing the night handoff: the two-receiver merge (+54.2 % complete groups), soft combining (+9.7 %, not shipped), scout rounds, and dated addenda to 2026-12-07 (spec revisions, the owner decision list, registered blocks 1 and 2). |

## Results, studies and reviews

| File | Date | Status | What it holds |
|---|---|---|---|
| [`november-2026.md`](november-2026.md) | 2026-11-27 | record | Results on the November 2026 recordings: the November 27 dual-frequency reconstruction of *My Happy Country* (1,500 slots, 1,150 supplied EVS frames), programme identification, replay steps, the November 19 comparison. |
| [`nov27-mask-validation.md`](nov27-mask-validation.md) | 2026-11-27 | record | How the frames and masks of the 30 s November 27 capture were validated: 1,500 slots, 355 checksum-supported frames, 795 supported by codec and programme measurements, 350 erasures. Its masks are specific to this capture. |
| [`issue-4-handoff.md`](issue-4-handoff.md) | 2026-12-02 | record | A review of issue #4, in which PWxDev, a group member, reports 252 decoded groups among 284 selected groups. Our own member I/Q gives 656 to 658 transform-only groups and 0 verified complete EVS words; the 252 cannot be checked, because the issue links no group ledger. |
| [`prior-art-2026-12-05.md`](prior-art-2026-12-05.md) | 2026-12-05 | record | A desk review of prior art for recovering TCX20 and HQ music and for a live decoder. No public code recovers the hidden TCX20 or HQ bytes; KoryoFront's repository has no licence. |
| [`upstream-hosts-2026-12-05.md`](upstream-hosts-2026-12-05.md) | 2026-12-05 | record | A desk study of the receiver projects the decoder could go to (KiwiSDR, OpenWebRX+, OpenWebRX, Dream, DecDRM, SDRangel and others): how to integrate, licence fit, acceptance risk, reach, and an interface sketch. No contact was made. |
| [`upstream-koryofront-licence-2026-12-05.md`](upstream-koryofront-licence-2026-12-05.md) | 2026-12-05 | record | A desk study of the licence risk from KoryoFront's code, which has no licence file: of its 48 scripts, 26 are byte-identical in `scripts/`, 20 modified and 2 absent. Not a legal ruling. |
| [`review-pwxdev-kcbs2-drm-player-2026-12-11.md`](review-pwxdev-kcbs2-drm-player-2026-12-11.md) | 2026-12-11 | record | A review of PWxDev's C++17 KCBS-2 player at version 0.1.4 (head `b9bc227`): what it is, ideas to learn from, claims to verify, points for the upstream work, the files read. Its decoder sources were not read, under the clean-room rule (M1 report D6). |
| [`upstream-onair-2026-12-11.md`](upstream-onair-2026-12-11.md) | 2026-12-11 | record | The onair desk study: OnAir (`adswill/OnAir`) and UberSDR in the fields of the 2026-12-05 hosts study. OnAir is a source and recognition host with its own DRM receiver; the study recommends a `kcbsd` input adapter for UberSDR first and a host entry at low priority. No contact was made. |

## Consults with Mythos (docs/consult/)

Mythos is a separate model session the project consults on hard questions. Its replies are advice; the owner decides.
Each briefing is followed by its reply. All are records. See also [`consult/README.md`](consult/README.md).

| File | Date | Status | What it holds |
|---|---|---|---|
| [`consult/mythos-next-direction.md`](consult/mythos-next-direction.md) | 2026-12-05 | record | A memo ranking the next lines of work after the December 4 reference labels: coverage first (the listener was silent or concealed 67 to 78 % of the time), then a post-processor, FCB (fixed-codebook) labels, music labels. |
| [`consult/mythos-music-strategy.md`](consult/mythos-music-strategy.md) | 2026-12-05 | record | A memo: the 25 % music line (M2) is not reachable from the I/Q alone in two weeks, and probably not this winter; it defines the six M1 conditions ("music covered") and the experiments E1 to E3. |
| [`consult/mythos-briefing-2026-12-05-evening.md`](consult/mythos-briefing-2026-12-05-evening.md) | 2026-12-05 | record | The evening briefing on progress against the two memos above, with ranked open questions. |
| [`consult/mythos-evening-reply-2026-12-05.md`](consult/mythos-evening-reply-2026-12-05.md) | 2026-12-05 | record | The reply: four corrections, the advice to tie the shipping bar to M1, answers Q0 to Q8 and an order of work. |
| [`consult/mythos-briefing-2026-12-05-keying.md`](consult/mythos-briefing-2026-12-05-keying.md) | 2026-12-05 | record | The keying briefing: the owner's listen ranked the estimator last, and the per-group key solver keys about 88 to 90 % of received groups live. |
| [`consult/mythos-keying-reply-2026-12-05.md`](consult/mythos-keying-reply-2026-12-05.md) | 2026-12-05 | record | The reply: withdraw the estimator but do not retire it, a margin of at least 5 is safe live (0 errors in 1,782, a bound of about 0.17 %), and use an eight-column margin for key bytes 12 to 15. |
| [`consult/mythos-briefing-2026-12-05-specs.md`](consult/mythos-briefing-2026-12-05-specs.md) | 2026-12-05 | record | Five questions from the reviews of the three M1 analysis specifications. |
| [`consult/mythos-specs-reply-2026-12-05.md`](consult/mythos-specs-reply-2026-12-05.md) | 2026-12-05 | record | The reply: quote the 1,782 bound as the batch harness's number, freeze a top-key-only isolated gate, and answers on the role-1 audit, on making the receiver conform to the eight-column margin rule of protocol section 7 ([Rule RF](glossary.md#rule-rf)), and on the listening session. |
| [`consult/mythos-briefing-2026-12-11-m1-report.md`](consult/mythos-briefing-2026-12-11-m1-report.md) | 2026-12-11 | record | The briefing with the M1 registered results and five questions on how to record M1. |
| [`consult/mythos-m1-report-reply-2026-12-11.md`](consult/mythos-m1-report-reply-2026-12-11.md) | 2026-12-11 | record | The reply: record "M1 not met", print the [RR1](glossary.md#rr1) sentence for each frequency (both are quoted below this table), keep the role-1 fill row of the policy table (protocol section 1) unchanged for this registration, qualify the "exact" label, and let the listening session stand, with the short break between its two sittings recorded as a deviation (single listener, aware of the hypotheses). |
| [`consult/mythos-briefing-2026-12-11-upstream-abi.md`](consult/mythos-briefing-2026-12-11-upstream-abi.md) | 2026-12-11 | record | The briefing from the upstream-preparation session: the draft live semantics of `libkcbs-core` (platform model, finality, late data and counter discontinuities, the merge rule, pushing units instead of records) and six questions. |
| [`consult/mythos-upstream-abi-reply-2026-12-11.md`](consult/mythos-upstream-abi-reply-2026-12-11.md) | 2026-12-11 | record | The reply: keep the library single-threaded, with push only marking groups final and poll assembling and emitting one event at a time; finalise by a counter horizon in groups (4 groups match the [playout deadline D](glossary.md#playout-deadline-d) of 4 s; about 8 when the daemon applies D) and by a host call; never retract, emit late conflicts as events, and confirm a counter before it moves the horizon; packet-level pooling is normative, with room reserved in the ABI for the frame clock; conditions for pushing units; further hazards, among them that the library never reads a clock; and test vectors for each. |

The two RR1 sentences are line 15 of [`role1_report_3205.txt`](../examples/dec05/m1-capture/results/role1/role1_report_3205.txt)
and of [`role1_report_6140.txt`](../examples/dec05/m1-capture/results/role1/role1_report_6140.txt). What they mean for
the policy is in the glossary entry [Role-1 fill](glossary.md#role-1-fill).

> The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

> The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

## Credits and licences

| File | Status | What it holds |
|---|---|---|
| [`CREDITS.md`](CREDITS.md) | current, but incomplete (see the end of this row) | Who contributed code, recordings and analysis (KoryoFront, Martyn, the listening group and the group member who shared the November recordings, the Internet Archive entries), and the standards and software used: Dream, the specification of Digital Radio Mondiale (DRM) by ETSI (the European Telecommunications Standards Institute) and the EVS codec of 3GPP (the 3rd Generation Partnership Project). It was last changed on 2026-11-27, before the M1 capture, and does not name the receivers and other sources of that capture. [`readability-review-2026-12-11.md`](readability-review-2026-12-11.md) lists this as an open item for the owner. |
| [`NOTICE.md`](NOTICE.md) | current | Third-party notices for the Dream receiver and its MMJEE fork, the FAAD2 2.8.8 files, and the 3GPP EVS reference codec, which is not redistributed. |
| [`COPYING.FAAD2`](COPYING.FAAD2) | current | The FAAD2 licence text: a header on non-GPL use, then the GNU General Public License version 2. |

The licence texts of the project itself are [`../LICENSE`](../LICENSE) (GPL-3.0-only) and the files in
[`../LICENSES/`](../LICENSES/).

## Pages added by the readability pass (2026-12-11)

| File | Status | What it holds |
|---|---|---|
| [`README.md`](README.md) | current | This index. |
| [`consult/README.md`](consult/README.md) | current | What the consult folder holds, how a consult is recorded, and the consults in order. |
| [`glossary.md`](glossary.md) | current | The project's terms, each defined once, with a pointer to the formal definition. |
| [`news.md`](news.md) | record | The dated news entries that stood on the front page until 2026-12-11, moved unchanged except for their link targets. |
| [`readability-review-2026-12-11.md`](readability-review-2026-12-11.md) | record | The review record of the readability pass: each batch, its verifier and the verdict. Three of its open items were closed later on 2026-12-11 (status line at its top). |
