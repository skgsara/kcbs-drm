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
