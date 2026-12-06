# M1 amendments A-1 to A-8 (approved 2026-12-06)

These are the eight numbered amendments to the frozen protocol (`docs/M1-protocol-2026-12-05.md`) and the signed-off
capture plan (`docs/M1-capture-plan-2026-12-05.md`) that the three analysis specs need. They were raised as requests in
`examples/dec05/m1-capture/ANALYSIS-SPEC.md` section 8.5 ("Departures from frozen text") and put to the owner in
`docs/M1-owner-decisions-2026-12-06.md` (commit c7e1dc4c).

**Approval record.** On 2026-12-06 (about 04:50 UTC) the owner replied to that decision list with the words
"All recommended". I read this as approving the recommended option of every item in the list: all eight requests
below as written, the other owner items, the defaults, and the operational go-aheads as stated (scout rounds 3 and 4,
then the first registered block placed by the frozen rule). The recommended option of each item is the one that the
specs apply and mark `[PENDING DECISION <id>: <who>]`.

**Effect.** Each amendment below replaces only the quoted frozen sentence (or adds the stated rule); nothing else in
the protocol or the plan changes. The frozen files carry a pointer to this document in their changelog (protocol
section 8, plan section 10). The amendments are committed before any registered block is opened or analysed.
They are not the same thing as "Amendment 1" of `LISTEN-SESSION-SPEC.md` (the gate values fixed after the pilot
sitting), which is still to come and has its own commit before any registered render.

The frozen sentences below are quoted word for word from the frozen files, with the non-ASCII characters written in
ASCII (-> for the arrow, >= for the greater-or-equal sign, x for the multiplication sign, - for the em dash). The
amended text is the sentence of the "applied" column of the table in `ANALYSIS-SPEC.md` 8.5 at the time of approval
(spec sha256 of that spec at approval: see the commit). If a later spec revision changes a rule that an amendment
names, the amendment text here is what the owner approved.

## A-1. The 0.17 % bound is not claimed for the live gate (spec id A5)

- **Status:** approved 2026-12-06 (owner: "All recommended").
- **Spec row:** A5
- **Frozen sentence(s) replaced:** protocol 7: "Bound: **0 errors in the 1,782 labelled** of 2,272 accepted on sealed TEST -> one-sided 95 % bound **~0.17 %**."
- **Amended text:** The bound is carried only as a statement about the batch harness (3.6, the wording of row A5 above): no bound is claimed for the live gate until a registered capture measures its own error rate

## A-2. Live accept rule LA: top candidate only, isolated audit, no fallback (spec id A14)

- **Status:** approved 2026-12-06 (owner: "All recommended").
- **Spec row:** A14
- **Frozen sentence(s) replaced:** protocol 7: "The frozen per-group gate (`group_text_keys.py`, `ACCEPT_MARGIN=5.0`) is **per-group and history-free**, so batch and live make the same decisions."
- **Amended text:** The live accept rule is rule LA (3.6): only the top candidate may be accepted, after the isolated per-candidate role-0 audit and margin5 >= 5.0, with no alternative fallback; batch and live differ by design (on 757 development groups the two decisions differ on 1 with the same inputs, 3.6)

## A-3. Conceal-only half judged on informative excerpts only (spec id L1)

- **Status:** approved 2026-12-06 (owner: "All recommended").
- **Spec row:** LISTEN L1
- **Frozen sentence(s) replaced:** plan 8: "Every excerpt appears twice: shipped vs conceal-only, shipped vs estimator-alone."
- **Amended text:** LISTEN-SESSION-SPEC 6.8 and 11.6: a programme with fewer than 3 informative excerpts has no shipped-versus-conceal-only trial, and the trial of each of its excerpts is shipped-versus-estimator-alone; the conceal-only half of that programme reads C_NOT_TESTED and the session line counts it (LISTEN-SESSION-SPEC 11.6), and CONDITION2_LISTEN reads NOT_MEASURED (conceal-only half under-sampled: n informative of N_C_MIN) when the informative conceal-only excerpts of the C_TESTED programmes number fewer than N_C_MIN = 20, the excerpt count of protocol 6, with the estimator-half verdicts printed beside it (LISTEN pending decision L1); an excerpt in which shipped and conceal-only are identical is null by construction (4.3)

## A-4. Size of the estimator-alone half and the files a listening session commits (spec id L2)

- **Status:** approved 2026-12-06 (owner: "All recommended").
- **Spec row:** LISTEN L2
- **Frozen sentence(s) replaced:** plan 8: "Every excerpt appears twice: shipped vs conceal-only, shipped vs estimator-alone." and "40 test trials + about 20 validity and identical trials = about 60 trials x about 25 s = about 25 min, in **two sittings** (fresh ears)." and plan 8: "**Not in the repo:** the WAV clips and the answer sheet never enter the repository; they are sent to the owner as files, and only the answers (a small CSV) are committed."
- **Amended text:** LISTEN-SESSION-SPEC 9.1 and Appendix F: every excerpt has one primary trial and extra shipped-versus-estimator-alone trials bring that half to about 10 trials (E_TARGET = 10); 40 to 52 trials in two sittings of 20 to 26; the 20-excerpt minimum of protocol 6 is kept; and LISTEN-SESSION-SPEC Appendix F.6: the answers CSV is the only file with listener answers; listen-manifest.json, custody.json and trial-order.json (no audio, no answers) are committed before the sittings, key.json and selection.json after a VALID scoring (LISTEN-SESSION-SPEC 9.7)

The plan text of the amendment (`LISTEN-SESSION-SPEC.md` Appendix F, F.2 and F.6, as approved):

> F.2 Proposed text. "Every excerpt has one primary trial: shipped versus conceal-only if its programme has at least 3 excerpts in which the two arms differ (C_TESTED), shipped versus estimator-alone otherwise. Further shipped-versus-estimator-alone trials bring that half to about 10 trials in all
> (at least 2 in every C_TESTED programme, taken from the excerpts with the worst gaps, in round-robin over the programmes until 10). An excerpt never has two trials of the same pair. The 20-excerpt minimum of protocol 6 counts excerpts, not trials, and stands. About 20 validity and identical trials stay.
> Size: N + n_x + 20 trials, 40 to 52 at 20 excerpts, in two sittings of 20 to 26 trials (about 17 to 22 minutes in all)." The rules are 9.1 (counts), 9.4 (construction) and 11.3 (aggregation per excerpt).

> F.6 Files of plan section 8 (stage-1d decision D3-11; contract check G17). Plan section 8 names the answers CSV as what a session commits. The amendment adds: "Of the files of a listening session the answers CSV (answers-<session>.csv) is the
> only one that holds listener answers (the pilot has its own answers file, committed once before Amendment 1 of the spec); the scorer's listen-result.json is computed from it and the key and holds no input of its own. The files committed
> by the generator before the sittings are listed by name and contain no audio and no listener answers: results/listen/listen-manifest.json, results/listen/custody.json (sha256 of selection.json, of key.json and of each kit zip, order_sha256 of the
> trial order, the spec sha256 and the selection hash from which the SALT is derived, 9.3, and the rebuilds and follow_up_reason records) and results/listen/trial-order.json (it names no arm). key.json and selection.json are committed after a VALID
> scoring only (9.7). No clip is ever committed." This is part of request A-4.

## A-5. Hidden reference and floor from a development panel (spec id L3)

- **Status:** approved 2026-12-06 (owner: "All recommended").
- **Spec row:** LISTEN L3
- **Frozen sentence(s) replaced:** protocol 2: "**Every listen embeds a hidden reference and a deliberately-broken floor anchor** as a validity check."
- **Amended text:** LISTEN-SESSION-SPEC 5 and D7: the hidden reference and the floor are validity trials on a development-truth panel (the registered broadcast has no true audio) and the floors are frame-loss floors; the report says the trials show that this listener can tell reference from floor on development material through the same chain, not a reference for the broadcast

## A-6. Validity gates G1 and G3 with tolerances, G2 as a sanity line (spec id X5)

- **Status:** approved 2026-12-06 (owner: "All recommended").
- **Spec row:** LISTEN X5
- **Frozen sentence(s) replaced:** protocol 2: "If the floor anchor is not ranked last, or the reference not near the top, the listen is discarded as too coarse." and plan 8: "If the floor is not rejected or the reference not preferred, the session is discarded as too coarse, exactly as written."
- **Amended text:** LISTEN-SESSION-SPEC 11.2: the floor gate G1 passes with 7 of 8 floor trials rejected (at least 3 per kind), the identical-pair gate G3 with at most 1 of the 6 designed pairs preferred, and the reference gate G2 (4, 1) is a sanity line; the literal alternative (8 of 8 and 0 of 6, honest-listener pass about 0.47 for G1 and G3 together) is stated beside it

## A-7. One informed listener, never called blind (spec id L4)

- **Status:** approved 2026-12-06 (owner: "All recommended").
- **Spec row:** LISTEN L4
- **Frozen sentence(s) replaced:** protocol 2: "condition 2 is judged **by a blind listening check for the fallback arms**, not by the metrics."
- **Amended text:** LISTEN-SESSION-SPEC 0.1: one listener who knows the policy and the hypotheses; the arm of each clip and the trial order are hidden, the hypothesis is not; every report sentence says single listener, aware of the hypotheses, and never calls the check blind; a second listener who does not know the arms only by owner decision

## A-8. No listening session for the reception gaps of condition 3 (spec id L10)

- **Status:** approved 2026-12-06 (owner: "All recommended").
- **Spec row:** LISTEN L10
- **Frozen sentence(s) replaced:** protocol 3 heading: "Gaps defined and measured (condition 3) - a listening check"; plan 1 row 3: "gap frames scored separately (listening)" and "reported; listening check as 2"; plan 8 title: "Listening session (what condition 2 and 3 ask the owner to do)"
- **Amended text:** LISTEN-SESSION-SPEC 0 and its pending decision L10: only the received-unkeyed part of condition 3 is heard (inside the excerpts); the reception gaps (PLC of missing groups S6 S7, concealment of late groups S3 S4) are covered by the coverage numbers of ANALYSIS-SPEC only, with no listening session, so nothing of S3, S4, S6, S7 audio is heard

## Not amendments

These applied options read as conformance with the frozen text or are spec-level choices made before the freeze, so
they carry no amendment number (rows X3, ROLE1 R1 and A12 of the same table): X3 is a dated receiver change (the M8
gate is already required by protocol section 7; idle-provenance groups are read as usable, which the owner's answer
accepts); R1 sets group-level tiers for the role-1 audit; A12 keeps edge windows out of the aggregate and lists them.
