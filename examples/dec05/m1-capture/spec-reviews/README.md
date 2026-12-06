# Stage-1 independent reviews of the three M1 analysis specs (2026-12-05)

Verbatim dumps of the structured output of workflow wf_ea60561e-32b: for each spec, the writer's notes (decisions,
open questions, feasibility checks, unverified items) and the independent reviewer's findings (verdict, numbered
changes with evidence, re-checks, escalations). Verdicts: replay "freeze with changes" (19 changes, no blocker),
role-1 truth "not ready" (17 changes, 1 blocker), listening session "not ready" (17 changes, 3 blockers).
The specs next to this directory are WIP (unreviewed, not frozen) until the revision stage records its own reviews here.
Evidence paths inside these files point at session scratch directories that do not survive the session; every
number that a frozen spec relies on is to be committed as a small fixture instead.

## Stage 1b (2026-12-05, workflow wf_1830e837-621)

Three revisers applied the stage-1 changes in place; a fresh independent reviewer re-checked each spec by re-running
code on development data; a cross-spec consistency agent then compared all three against the protocol, the plan and
`mode_mix.py`. Files: `<spec>-reviser-report-stage1b.json` (what was applied, not applied, pending, regenerated
numbers), `<spec>-rereview-stage1b.json` (+ `-evidence-stage1b.txt`), `consistency-stage1b.json`
(+ `consistency-evidence-stage1b.txt`). Verdicts: all three "freeze with changes", no spec-level blocker; the
consistency pass found 2 blockers (report.json interface; unowned protocol-7 role-0 codec-gate audit), 10 majors,
14 minors, and a union of 42 pending decisions. The specs are still WIP: **re-reviewed, not frozen**.

## Stage 1c (2026-12-05 to 2026-12-06, workflow wf_4e1a3233-d8e)

Three revisers folded the 26 cross-spec consistency findings, the stage-1b re-review findings and the Mythos answers
into the specs against one interface contract (v2, C-1..C-13); fresh reviewers re-checked each spec; a last agent
checked the contract across the three. Files: `<spec>-reviser-report-stage1c.json`, `<spec>-rereview-stage1c.json`,
`contract-check-stage1c.json`. Verdicts: all three "freeze with changes", no blocker; the contract check lists
5 majors (rescue field `choice` versus `alt_choice`, `mixed_rx` definition, refusal granularity for an invalid or
partial block, `EVS_dec_traced` pin status, the conceal-only half under-sampled while the session line can print
PASS) and 14 minors, all text-level. The specs are still WIP: **re-reviewed twice, not frozen**.

## Stage 1d (2026-12-06, workflow wf_48230769-37e)

Three revisers applied the 19 contract-check findings (G1-G19) of stage 1c, the stage-1c re-review findings and the
decisions D3-1..D3-11 (rescue field, `mixed_rx`, per-frequency-block refusal, traced-decoder pin, Departures table,
unowned deliverables, naming). Fresh reviewers re-checked each spec by re-running code on development data; a last
agent checked the contract across the three. Files: `<spec>-reviser-report-stage1d.json`,
`<spec>-rereview-stage1d.json` (+ `-evidence-stage1d.txt`), `contract-check-stage1d.json`
(+ `contract-check-evidence-stage1d.txt`). Spec sha256 at review: ANALYSIS d9c3501e (1572 lines), ROLE1 aef30029
(1419 lines), LISTEN 243dcfcc (1453 lines). Verdicts: replay (ANALYSIS) "freeze ready" (open items are pending
decisions only), role-1 truth and listening session "freeze with changes" (no blocker, no major; eight and a few
one-line text defects). The contract check: no blocker, stage 2 can start; 2 majors (LISTEN key custody after a failed
session is stated two opposite ways; no Departures row for L10) and 7 minors, all text-level. Pending union: 44
distinct decisions, 13 need the owner (as numbered amendment requests or owner action), the rest stay at the
recommended default. The specs are still WIP: **re-reviewed three times, not frozen** (the freeze waits for the
owner's answers).

## Stage 1e (2026-12-06, workflow wf_2056321c-8ff)

A last text-fix pass on the stage-1d findings: three fixers (one per spec) applied the two majors (key custody after a
failed listening session was stated two opposite ways; no Departures row for L10, now request A-8) and the minors of
the stage-1d contract check and re-reviews; one fresh verifier then checked every diff hunk against the findings, the
ASCII/tab/TODO rules, the fixture manifests, the pending-decision audit, the key-custody wording, the amendment
numbering and quotes, and the byte-identical shared sentences. Files: `<spec>-fixer-report-stage1e.json`,
`verify-stage1e.json`, `verify-evidence-stage1e.txt`. Verifier: no blocker, no major; ANALYSIS "freeze ready", ROLE1
and LISTEN "freeze with changes" (small text and test items only). The orchestrator then applied the verifier's seven
minor text items by hand (LISTEN: three "no margin8" statements, UT24 published-after-VALID assertion, the genuine-M8LO
definition on ks[0..11], status line; ROLE1: two TS14 refusal cases, the dev margin8 clause; ANALYSIS and ROLE1: the
X3 amendment cell). Those seven edits were checked only mechanically (ASCII, fixture manifests), not re-reviewed.
`L2` and `X5` now carry who = owner in LISTEN (Mythos was already consulted on both); the stage-1c and stage-1d
`pending_union` dumps in this directory still say "both" and are kept verbatim. The analysis and role-1 fixture
manifests record no spec sha; the freeze commit's pin script decides whether to add one. Pending decisions: 44
distinct ids, unchanged.

## Stage 2, steps 1 to 3 (2026-12-06, workflow wf_2816fbdd-00f)

Builder, independent verifier, fixer and a second independent verifier for each of: step 1 (clock, arrival, merge,
context; `m1lib/`), step 2 (keys and rule LA), step 3 (`receiver_m8.py`). Record: `stage2-steps1-3-review.md` (verdicts,
mutation figures, residual minor test gaps, and the numbered list of spec issues for the freeze commit; none edited into
the specs yet). Verdicts: step 1 accept, step 2 accept, step 3 accept with changes (five minor test gaps). The full
tests directory runs 484 passed, 1 skipped on the committed tree. The pinned scheduler builder needs the pinned
interpreter (`work/venv311`, numpy 1.26.4); the pin script must name it.

## Stage 2, step 6 (2026-12-06, workflow wf_aec32e11-f0b)

`role1_audit.py` and `test_role1_audit.py`: builder, independent verifier (10 major findings), fixer, second independent
re-verifier (accept). Record: `stage2-step6-review.md` (mutation 84 of 86 caught, the 2 survivors provably equivalent;
17 spec issues for the freeze commit, none edited into the specs). 48 tests passed on the committed tree.

## Stage 2, step 4a (2026-12-06, workflow wf_cb0ea6bc-6d4, lane A)

Taxonomy, word accounting, the three numbers, coverage rows and programme parity (`m1lib/taxonomy.py`, `words.py`,
`coverage.py`): builder, independent verifier, fixer, second independent re-verifier (accept). Record:
`stage2-step4a-review.md` (198 tests; mutation 51 of 58 caught, 4 equivalent, 1 guarded by step 1, 2 minor gaps; 11 spec
issues for the freeze commit, none edited into the specs).
