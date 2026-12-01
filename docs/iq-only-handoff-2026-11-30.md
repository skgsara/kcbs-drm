# IQ-only decoding · session handoff (2026-11-30)

**All three week-1 decision gates are decided:**
- **Key sweep (C):** null; closed.
- **Byte sensitivity (A1):** exact bytes are needed.
- **Identifiability (A2):** retire the per-group bit-exact milestone.

The next work is in the [revised roadmap](iq-only-roadmap.md): A3.0 (confidence-gated partial decode) and B (text-key coverage). The key sweep's seed scan finished on 2026-12-01 with no match, so C is closed.

## Where the results are

| Study | Outcome | Page |
|---|---|---|
| C · weak-construction key sweep | No hit in about 5.0 × 10^12 tuples across four families, nor in the 2^32 seed scan over 18 library generators (5.24 × 10^13 windows as enumerated). All five reviewed; C is closed | [key-sweep results](../examples/nov30/key-sweep/results.md) |
| A1 · byte sensitivity | Music needs almost every masked byte exact. In speech, exact early bytes recover most intelligibility | [A1 results](../examples/nov30/byte-sensitivity/results.md) |
| A2 · identifiability | Retire. No score put all 27 hidden bytes of a group at rank 1 (0 of 22 groups), but single bytes are often identifiable | [A2 results](../examples/nov30/identifiability/results.md) |

Each study has a registered `protocol.md`, a reviewed results page, and receipts next to it. All three were reviewed adversarially. The review records for A2, the SM4 half of C and C's seed scan are in their `receipts/` folders.

## What is in git, and what is not

`work/` is not tracked. A fresh clone has none of these, and they must be rebuilt before anything decodes audio:
- **The EVS reference.** The 3GPP TS 26.443 floating-point source belongs at `work/ref/evs/src/c-code`. Then build:
  - the reference decoder: `python scripts/build_evs_gcc_independent.py --out work/evs_gcc_independent`;
  - the candidate decoder: `python scripts/build_evs_candidate_decoder.py`.
- **The A1/A2 streams.** `python examples/nov30/common/prepare_streams.py work/phase1/streams`.
- **The key-sweep corpus and binaries.** See the Reproduce section of the key-sweep results and each family's `REPRODUCE.md`.
- **The A2 run.** `items.npz` (40 MB) is rebuilt by the commands in the A2 results. Its SHA-256 is in `receipts/sha256.txt`.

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

## Rules still in force

- The syn-test sources, the transfer split and TEST truth stay sealed for mask methods. Do not run `build_mask_benchmark.py` tasks.
- TEST is spent for the frozen mask methods. A new method needs its own registration and freeze, and new prospective held-out data.
- The key sweep's registered corpus read keys, counters and text (never audio) from the TEST captures and the transfer split's March dumps. There was no hit, so their status for mask methods is unchanged.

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
