# Owner confirmation of step 6, 2026-12-14 UTC

The owner reviewed the [step 6 work](next-session-kcbsd-2026-12-13.md) at `ad3fc53` and replied,
"Yes, I confirm Step 6." The owner asked for a documentation update, a commit, a merge into `main`,
a push and a prompt for the next session.

## What the owner confirmed

- The [command-line receiver](../upstream/kcbsd/README.md) at `ff99da5`, with its
  [author record](../upstream/kcbsd/PROVENANCE.md) at `41d6f32`. It accepts dumps and KCBX streams.
  Layer 1 is the default. Build with `KCBS_ENABLE_KEYS=1` to include layer 2. The `kcbs-receiver`
  and `dream` entry points report `demod: no`.
- The [Enhanced Voice Services (EVS) wrapper](../upstream/evs-plugin/README.md) at `42c8af5`.
  The MIT-licensed wrapper stays in this repository under decision D7. Audit is off by default.
- The [receiver audit](../upstream/kcbsd/PARITY-PROVENANCE.md) and
  [wrapper audit](../upstream/evs-plugin/PARITY-PROVENANCE.md) at `ad3fc53`. The independent
  verifier accepted both components with zero required or recommended fixes outstanding.
  All 95 cases passed, including seven recorded cases. The six pooled development dumps
  yielded 902 groups, of which 865 were complete idle groups.

The wrapper tests used mock decoders. They did not establish compatibility with a particular
3rd Generation Partnership Project (3GPP) release, audio quality or live reception.
A Dream demodulator build still needs a separate owner decision.

## What comes next

[Step 7](upstream-prep-plan-draft-2026-12-11.md#later-sessions-each-started-by-the-owner) covers local
adapter drafts. The owner decides the licence of each host's draft before it is written.
The first drafts are codec-free and key-free. Step 8 covers a short proposal for each host.
[Decisions D7 and D8](owner-decisions-2026-12-11.md) still apply. Each maintainer contact needs
separate approval. This decision leaves [milestone M1](M1-registered-report-2026-12-11.md) unchanged.
