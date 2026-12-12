# Consults with Mythos

This folder holds the project's consults with Mythos, a separate model session that the project asks about hard
questions (protocol, statistics, design choices with trade-offs). A consult is advice: it decides and registers
nothing, and the owner decides. Every file here except this README is a dated record and is not edited. Their status
and a one-line summary of each are in the [docs index](../README.md#consults-with-mythos-docsconsult).

## How a consult is recorded

- The briefing is saved as sent: `mythos-briefing-<date>-<topic>.md`.
- The reply is saved verbatim: `mythos-<topic>-reply-<date>.md`. Its header names the briefing it answers
  and, except in the evening reply, the Mythos session id.
- Two earlier memos have no separate briefing file: `mythos-music-strategy.md` and `mythos-next-direction.md`. Each
  lists at its top the files Mythos read.

The replies name three consult sessions: `session_01Afh4hYqss1t5fEUnJtg1CL` (the keying and specs consults of
2026-12-05), `session_01Afh4hZYYrQWLfNb49XQxSu` (the consult of 2026-12-11 on the report of
[milestone M1](../glossary.md#m1), the bar for shipping the music path) and `session_01Afh4hZdU2THbfD4cfDmSsy` (the
consult of 2026-12-11 on the live semantics of [`libkcbs-core`](../glossary.md#libkcbs-core)). The December 5
handoff names `session_01Afh4hVmJhaKtZDyxndKuT1` for the next-direction memo. The current brief,
[`../next-session-upstream-prep-2026-12-11.md`](../next-session-upstream-prep-2026-12-11.md), says how to start a new
one.

## Files, in the order of the consults

| Date | Briefing | Reply or memo | Subject |
|---|---|---|---|
| 2026-12-05 | (none) | [`mythos-next-direction.md`](mythos-next-direction.md) | What to do after the December 4 reference labels. |
| 2026-12-05 | (none) | [`mythos-music-strategy.md`](mythos-music-strategy.md) | The music strategy before upstreaming; the origin of the six M1 conditions. |
| 2026-12-05 | [`mythos-briefing-2026-12-05-evening.md`](mythos-briefing-2026-12-05-evening.md) | [`mythos-evening-reply-2026-12-05.md`](mythos-evening-reply-2026-12-05.md) | Progress against the two memos; tie the shipping bar to M1. |
| 2026-12-05 | [`mythos-briefing-2026-12-05-keying.md`](mythos-briefing-2026-12-05-keying.md) | [`mythos-keying-reply-2026-12-05.md`](mythos-keying-reply-2026-12-05.md) | The owner's listen verdict on the estimator, and running the key gate live. |
| 2026-12-05 | [`mythos-briefing-2026-12-05-specs.md`](mythos-briefing-2026-12-05-specs.md) | [`mythos-specs-reply-2026-12-05.md`](mythos-specs-reply-2026-12-05.md) | Five questions from the reviews of the three M1 analysis specifications. |
| 2026-12-11 | [`mythos-briefing-2026-12-11-m1-report.md`](mythos-briefing-2026-12-11-m1-report.md) | [`mythos-m1-report-reply-2026-12-11.md`](mythos-m1-report-reply-2026-12-11.md) | How to record M1: the standing, rule [RR1](../glossary.md#rr1) of the role-1 audit, the [honest label](../glossary.md#honest-label), and the 63 s gap between the two sittings of the listening session (single listener, aware of the hypotheses). |
| 2026-12-11 | [`mythos-briefing-2026-12-11-upstream-abi.md`](mythos-briefing-2026-12-11-upstream-abi.md) | [`mythos-upstream-abi-reply-2026-12-11.md`](mythos-upstream-abi-reply-2026-12-11.md) | The live semantics of the shared decoder library `libkcbs-core`: platform model, finality, late data, the merge rule and pushing units. |
