# IQ-only decoding · session handoff (2026-11-30)

**All three week-1 decision gates are decided:**
- **Key sweep (C):** null; closed.
- **Byte sensitivity (A1):** exact bytes are needed.
- **Identifiability (A2):** retire the per-group bit-exact milestone.

The next work is in the [revised roadmap](iq-only-roadmap.md): A3.0 (confidence-gated partial decode) and B (text-key coverage). The key sweep's seed scan finished on 2026-12-01 with no match, so C is closed.

**Superseded on December 1.** Start from the [December 1 handoff](handoff-2026-12-01.md#start-here-next-session) instead.
- That session froze A3.1-T version 2 and E1, and left E1 to be resumed.
- The questions for the group member are still not sent.
- The seed scan finished with no match, and C is closed. See [The seed scan (finished)](#the-seed-scan-finished).
- [Rules still in force](#rules-still-in-force) still apply.

The paragraph below is kept as written on November 30. The seed-scan parts of this page were updated on December 1, when C closed.

**Start here next session (November 30).** The current plan for TCX20 and HQ recovery is the [handoff review's next steps](handoff-review-2026-11-30.md#next-steps); its first two items are still open. Item 1, the questions for the group member, is prepared but not sent. Item 2, A3.1-T version 2, is the top priority: freeze it with a recorded protocol hash, then extend it to roles 2–3. A3.0 and B are unchanged and can run alongside.

*Added later on November 30.* A group member's handoff claims a full blind key for one HQ music group. Our [review](handoff-review-2026-11-30.md) supports it, as locally unique, with evidence it did not use (all but 3 fine-gain bits), and adds A3.H, registered HQ whole-role recovery, to the plan. Four development studies that evening ([results](handoff-review-2026-11-30.md#results-of-plan-steps-24), receipts in [examples/nov30/a3h](../examples/nov30/a3h/README.md)) found three things:
- on synthetic music, TCX20 role-1 j5–j8 are identifiable from continuity on prefix-determined lines;
- the blind pure-HQ pipeline fails at its Stage 2;
- exact HQ commits are worth having in HQ-heavy music.

A second round late that evening ([results](handoff-review-2026-11-30.md#round-2-results), receipts in [examples/nov30/a3h2](../examples/nov30/a3h2/README.md)) found three more, again on synthetic music:
- a blind TCX20 role-1 pipeline commits exact j5–j8 in 132 of 170 evaluation roles that have at least 4 TCX20 frames free of ctx-HM (n_gate ≥ 4; a scope set after the results), with no wrong j5–j8. j9 must be committed only when no other gate-surviving class shares the selected j5–j8;
- even oracle-exact role-1 bytes cannot reach A1's 25% line, and with oracle-exact commits a wrong TCX20 j10 gives back a median 20% of the gain at frame level and 16% under whole-role output (up to 27% in one source);
- HQ Stage 4 is now cheap and bit-exact. A new Stage 2 hands the truth on in 13 of 20 roles, which is better but not fixed. Acceptance abstains on 19 of 20 with the absolute floor, and without it a fully wrong key got through.

## Where the results are

| Study | Outcome | Page |
|---|---|---|
| C · weak-construction key sweep | No hit in about 5.0 × 10^12 tuples across four families, nor in the 2^32 seed scan over 18 library generators (5.24 × 10^13 windows as enumerated). All five reviewed; C is closed | [key-sweep results](../examples/nov30/key-sweep/results.md) |
| A1 · byte sensitivity | Music needs almost every masked byte exact. In speech, exact early bytes recover most intelligibility | [A1 results](../examples/nov30/byte-sensitivity/results.md) |
| A2 · identifiability | Retire. No score put all 27 hidden bytes of a group at rank 1 (0 of 22 groups), but single bytes are often identifiable | [A2 results](../examples/nov30/identifiability/results.md) |
| Review of the HQ blind-recovery handoff | The claimed key for 43752489 is locally unique apart from 3 fine-gain bits; one group, no ground truth. Adds A3.H | [review](handoff-review-2026-11-30.md), [receipts](../examples/nov30/handoff-review/README.md) |
| Steps 2–4: decoys, blind HQ beam, HQ value, TCX20 kill test | TCX20 has both evidence types; the blind HQ pipeline fails at Stage 2; exact HQ commits pay in HQ-heavy music | [results](handoff-review-2026-11-30.md#results-of-plan-steps-24), [receipts](../examples/nov30/a3h/README.md) |
| Round 2: A3.1-T pipeline, TCX20 value, HQ Stage 2 | Exact j5–j8 in 132 of 170 n_gate ≥ 4 roles, none wrong; role 1 alone cannot reach the 25% line; HQ acceptance is the blocker | [results](handoff-review-2026-11-30.md#round-2-results), [receipts](../examples/nov30/a3h2/README.md) |

Each study has a registered `protocol.md`, a reviewed results page, and receipts next to it. All three were reviewed adversarially. The review records for A2, the SM4 half of C and C's seed scan are in their `receipts/` folders. The later studies (review, steps 2–4, round 2) are development evidence: each was checked by an adversarial verifier, whose `verify/report.md` overrides the study README where they disagree.

## What is in git, and what is not

`work/` is not tracked. A fresh clone has none of these, and they must be rebuilt before anything decodes audio:
- **The EVS reference.** The 3GPP TS 26.443 floating-point source belongs at `work/ref/evs/src/c-code`. Then build:
  - the reference decoder: `python scripts/build_evs_gcc_independent.py --out work/evs_gcc_independent`;
  - the candidate decoder: `python scripts/build_evs_candidate_decoder.py`.
- **The A1/A2 streams.** `python examples/nov30/common/prepare_streams.py work/phase1/streams`.
- **The key-sweep corpus and binaries.** See the Reproduce section of the key-sweep results and each family's `REPRODUCE.md`.
- **The A2 run.** `items.npz` (40 MB) is rebuilt by the commands in the A2 results. Its SHA-256 is in `receipts/sha256.txt`.
- **The HQ and TCX20 probes and the A3 study scratch.** The patched ETSI copies and built probes are not in git. The re-run recipes are in the [handoff-review](../examples/nov30/handoff-review/README.md), [steps 2–4](../examples/nov30/a3h/README.md) and [round 2](../examples/nov30/a3h2/README.md) indexes: regenerate the patched files from the committed diffs, rebuild the probes and `libenvdec.so`, and copy the receipts back to `work/handoff-check/`, `work/a3h/` and `work/a3h2/`.

The committed receipts hold every figure quoted on the results pages.

## The seed scan (finished)

The 2^32 seed scan over 18 library generators finished at 04:38 UTC on 2026-12-01, with no match.
- **Interruptions.** The container went away twice, at about 09:00 UTC on 2026-11-30 and at 01:54 UTC on 2026-12-01.
  - Each time, the scan resumed from the first unfinished generator, which restarted from seed 0.
  - A pre-resume check (`resume_check.py`) passed each time: corpus SHA, targets, selftest, and 18/18 plants found.
- **Receipts.** Everything is in `examples/nov30/key-sweep/receipts/seedscan/`:
  - per-generator result files for all 18 generators, and hit logs for 13 of them;
  - `summary.json` (verdict `null`, complete);
  - the resume checks and a decoy negative control;
  - the review records `review_phase1.json`, `review_phase2.json` and `review.json`.
- **Results page.** The key-sweep results page has the seed-scan section and the updated null statement.
- **Re-running from scratch.** Follow the key-sweep Reproduce section. The full run takes about 20 hours with 3 threads.

A hit would have voided A2's decision. There was none, so the decision stands.

## Next steps (from the roadmap)

1. **A3.0, confidence-gated partial decode.** Register the policy before measuring:
   - commit params' ≥ 0.98 calls on hidden bytes;
   - decode ACELP role frames once their early bytes are committed;
   - conceal TCX20 and HQ role frames whose must-exact bytes are not all committed.

   Measure the steady state with A1's harness (`examples/nov30/byte-sensitivity/steady.py`) against the no-recovery baseline: role 1 filled from a neighbouring frame and roles 2–3 concealed (speech eSTOI 0.49). The gain must come from committed bytes. A3.0 can only gain in ACELP frames.
2. **B, text-key coverage.** About 30% of complete groups live, against about 80% in archives. The means are a CRC-constrained record search, templates from the bulletin archive, and handling of carousel period changes.
3. **A3.1, whole-role inference** for the late bytes (TCX20 j4–j8 first), then the A4 gate, as in the roadmap.
4. **A3.1-T, then A3.H.** A3.1-T is a TCX20 role-1 pipeline built on prefix-determined continuity and the exact termination gate, and it is first in A3.1. Next: freeze version 2 (eligibility n_gate ≥ 4; j9 committed only when no other gate-surviving class shares the selected j5–j8, with j9 bits that vary inside the class flagged), extend it to roles 2–3 with the recovered role 1 as reference, and look for evidence that resolves j10. A3.H needs wider d2 cut-offs and a new acceptance rule, calibrated on prefix-absent pools, before a freeze. Both need a measured false-accept rate, registration and held-out data. See the [handoff review](handoff-review-2026-11-30.md#next-steps).

## Rules still in force

- The syn-test sources, the transfer split and TEST truth stay sealed for mask methods. Do not run `build_mask_benchmark.py` tasks.
- TEST is spent for the frozen mask methods. A new method needs its own registration and freeze, and new prospective held-out data.
- The key sweep's registered corpus read keys, counters and text (never audio) from the TEST captures and the transfer split's March dumps. There was no hit, so their status for mask methods is unchanged.
- Sealed files are not even listed or stat-ed. Never traverse `contrib/` or `examples/` recursively (`find`, `ls -R`, `du`, glob). One round-2 study broke this with a metadata-only `find`; it is disclosed in its receipts.
- Record a hash of each protocol before its evaluation runs, design false-accept controls that can reach the accept rule, and make tie-breaks deterministic.

## Small follow-ups found in review (not done)

- **Seed scan, optional coverage extensions.** None of these affects the null within its stated coverage.
  - Raise `NOUT` in `seedscan.c` so that stride 3 and the Python `randrange` stream reach offset 64 (offset 44 included).
  - Add stride 2 (CPython `int(random()*256)`, Python 2 `randrange`).
  - Add a word-reversed target form (`getrandbits(128).to_bytes(16, 'big')`) and 32-bit halves for the 64-bit generators.
- **Seed scan, hardening.**
  - Do the .NET seeding in unsigned arithmetic (it relies on signed overflow, which GCC 13 wraps), and add a KAT at an overflowing seed.
  - Extend `selftest.py` to edge seeds (2^31 and above) and to `--plant` streams.
  - Make `seedscan` exit nonzero when given more than 12 targets.
  - Plant at the coverage edges and in every extraction rule.
- The exhaustive family's `sweep.py control()` should record the binary's SHA-256. `report.py` should check it, and should require every control file to exist.
- The A2 score run should store per-frame components in float32 next time, so that joint metrics need no bracket.
