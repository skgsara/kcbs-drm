# M1: the decisions that are yours (2026-12-06)

Status: the three analysis specs (`examples/dec05/m1-capture/{ANALYSIS,ROLE1-TRUTH,LISTEN-SESSION}-SPEC.md`) were
re-reviewed three times by fresh agents that re-ran the checks on development data, then checked once more after a last text-fix pass (stage 1e). No blocker or major finding is open; the committed state is "WIP, re-reviewed, not frozen". Nothing is
frozen, no registered block is recorded, no Kiwi is connected. The 44 open decisions in the specs split into the
items below (they need you) and a default list at the end (they stay at the recommended option unless you object).
None of this blocks the stage-2 build. The items gate two things: the **freeze commit**, and **the first look at a
registered block**.

How to answer: "all recommended", or "recommended except <id> = <your choice>". A "no" on an amendment request
keeps the frozen sentence as written and I restate the affected spec rule accordingly.

## 1. Eight departures from frozen text (numbered amendment requests)

Each is a place where the applied spec rule differs from a sentence in the frozen protocol or the signed-off plan.
The table with both sentences quoted word for word is `ANALYSIS-SPEC.md` section 8.5 ("Departures from frozen
text"). If you approve, the amendment is committed (with its commit id) before any registered block is opened; if
you decline, the frozen sentence stands.

| # | spec id | what changes | recommendation | cost |
|---|---|---|---|---|
| A-1 | A5 | Do not claim the "0 errors in 1,782, bound 0.17 %" figure for the live gate (protocol 7 calls it history-free). The batch harness that produced it carries decoder state across groups; the live gate does not. They differ on 1 of 757 Dec-4 groups (44406886) and on 3 of 552 live-causal groups. Mythos agrees it does not transfer. | do not transfer; the live gate carries no error bound until a registered capture measures one | the 0.17 % headline is lost for the live gate |
| A-2 | A14 | Live accept rule: top key candidate only, isolated per-candidate audit, no fallback to an alternative (rule LA). Groups where only an alternative would pass go to a separate reported "rescue" line. | adopt LA | costs 0 of 757 Dec-4 accepts; it would have avoided the one wrong key found; departs from protocol 7 wording |
| A-3 | L1 | Conceal-only half of condition 2 is judged only on informative excerpts (at least 12 fill slots; a programme is tested only if it has 3 such excerpts); fewer than 20 informative excerpts reads NOT_MEASURED, with the estimator-half verdicts printed beside it. | adopt | on TCX or HQ heavy music condition 2 will often read NOT_MEASURED (0 of 257 eligible dev TCX windows are informative) |
| A-4 | L2 | Estimator-alone half cut to about 10 trials (40 to 52 trials in all, literal plan 8 is 60); amendment text drafted in `LISTEN-SESSION-SPEC.md` Appendix F. | adopt | E halves of 2 to 4 excerpts have limited power; saves 2 to 4 minutes per sitting |
| A-5 | L3 | The hidden reference and the floor are built from a fixed development panel (CD recordings and a broadcast programme with a known true decode, same codec and chain), because a live broadcast has no true audio. | adopt | validity is shown on development material, not broadcast content |
| A-6 | X5 | Validity gates: G1 floor rejected in at least 7 of 8 (3 per kind), G3 at most one of six identical pairs preferred, G2 a sanity line only. | adopt | an honest listener passes all gates with probability 0.84 (0.44 on the literal wording); tolerances let a slightly coarse listener pass |
| A-7 | L4 | One listener (you), reported as "single listener, aware of the hypotheses", never called blind; a second listener only if you name one, scored separately. | adopt | arm identity can be audible (the estimator has a timbre) |
| A-8 | L10 | No listening session for the reception gaps (PLC of missing groups, concealment of late groups); those are covered by the coverage numbers only. Protocol 3 and plan 1 call condition 3 a listening check. | adopt | no audio of those gaps is ever heard; a listening session would need a second kit type, a selection rule and more trials |

## 2. Other decisions that are yours

| id | question | recommendation | cost |
|---|---|---|---|
| X3 with R5, L8, A6 | Gate role-1 fill AND role-2/3 solved slots on the eight-column margin M8 >= 5.0, in a new wrapper module `receiver_m8.py` (no pinned file edited). Protocol 7 already requires M8 >= 5.0 wherever role-1 bytes are used, so this is conformance, not an amendment, but it changes what the receiver plays. | yes | 11 of 506 Dec-4 groups lose role-1 fill; 330 of 15,180 solvable words are concealed. Earlier listening figures (0.699 / 0.750) and the Dec-4 renders used the loose fill. Idle-provenance groups carry no margin and count as usable; 0 such groups on Dec-4. |
| L5 | Pilot sitting on development material (about 10 minutes of your time) after the freeze and before any registered render, then one numbered amendment fixing the gate values (G1, G2, G3, TOL). | yes | the amendment cannot be repeated; with no pilot the gates stay at assumed-model values and a mis-set gate costs a repeat session |
| A2 | Which blocks enter the aggregate. Session = UTC date of block start. A frequency-block that is invalid or partial contributes nothing and is listed NOT MEASURED ("n of m blocks measured"); counts per frequency, never pooled. | as recommended | a bad block removes its share of that frequency, and a block cannot be dropped after its numbers are seen |
| R1 | Role-1 audit headline: group-level bound with the cluster figure as a sensitivity line; tiers by CRC-verified groups (bounded at 299 with coverage 0.80, partial 59 to 298, not measured below 59). A spec-level choice (no frozen sentence). | as recommended | Dec-4 merged bound is 2.63 %; the cluster-level tier is unreachable on a carousel of about 100 texts |
| X1 | Four deliverables no spec owned: protocol 7 role-0 codec gate (report only, ROLE1 4.5), condition-1 unnamed-slot count, role-0-as-hidden truth runner, protocol 3 "3-point clause" (a report line, not a gate). | ROLE1 4.5 plus orchestrator-owned stage-2 pieces | new code and tests; the codec gate is zero by construction among accepted groups, so please say whether that satisfies the protocol 7 audit sentence |
| X7 / A7 | Disk and schedule: analysis refuses below 6 GB free, the listening generator below 15 GB; never analyse while a recorder runs; pack night 1 to a data branch before the night-2 analysis. 47 GB are free. | as recommended | one packing step from you between the nights |
| A15 | One re-analysis allowed (idle machine) for a block that stopped partial at the 3 h wall; both reports published, the second never replaces the first. | yes | none beyond one run |
| R3 / X4 | The role-1 read-out rule (RR) is a report sentence only; the shipped policy and arm S are unchanged. | as recommended | the Dec-4 merged row (2.63 %) would fire RR1 while arm S still plays fill |
| L9, L11, L13 | L9: fewer than 20 excerpts reads NOT_MEASURED. L11: a failed session stands; at most one follow-up (new SALT, new excerpts, reason written first); the answer key is published after any VALID scoring. L13: one listening session over all blocks. | as recommended | a short supply can leave condition 2 unmeasured |

## 3. Operational go-aheads

- Scout rounds 3 and 4 at about 08:30 UTC today (about 20 of the 40 minutes remain), then the first registered block
  placed by the frozen rule. Recording needs only the programme rule and D, which are already committed. I have not
  started anything and will not start a registered block without your yes.
- No data-branch pack tonight: no registered block exists yet. I will ask at the start of the night when there is
  one, naming branch and size.
- No Kiwi connection.

## 4. Stays at the recommended default unless you object

A1 (literal D = 4 s, no safety margin), A3 (no clock checks before the analysis pieces are committed), A4, A8 to A13,
A6 threshold 5.0, R2, R6, R8 to R11, L6, L7, L12, X2, X6. One-line rationale for each is in the "Pending decisions"
table at the end of each spec.

## 5. Flags I carry over

- The clean-room core was written and implemented by the same agent, so it is not a two-person clean room; whether it
  is legally sufficient, and any licence or relicensing, is yours.
- Mythos's advice is recorded in `docs/consult/mythos-specs-reply-2026-12-05.md`; it is advice, you decide.

## Owner's answer (recorded 2026-12-06, about 04:50 UTC)

The owner replied: **"All recommended"**. Recorded verbatim; read as approving the recommended option of every item
above (A-1 to A-8, the other owner items, the defaults, and the go-aheads as stated). The eight amendments are written
out in [`M1-amendments-2026-12-06.md`](M1-amendments-2026-12-06.md). What follows from the answer:

- The specs' pending markers become "decided: owner, all recommended, 2026-12-06" at the freeze commit (the table of
  pending decisions of a frozen spec is empty, contract C-13). The freeze waits for the stage-2 pieces and the pin
  script, as in the build order, not for further answers.
- The pilot on development material (L5, about 10 minutes of the owner's time) comes after the freeze and before any
  registered render; the owner will be asked for a time then.
- Scout rounds 3 and 4 at about 08:30 UTC, then the first registered block placed by the frozen rule.
