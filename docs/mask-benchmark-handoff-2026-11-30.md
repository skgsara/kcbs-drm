# KCBS-2 mask-benchmark handoff · November 30, 2026

**The four frozen mask methods have now been scored on every planned set except the registered syn-test (TH) run, which was not done.** Params is the only method with a
usable top-1. Its high-confidence byte calls held on every set with enough calls. Its top-1 depends strongly on
the audio mode class. The next research topic is whole-role mask recovery. Any new or changed method needs its
own registration and its own sealed sets: the TEST split is spent for these methods.

## Results so far

The four frozen methods (params, learned-disc, rule-prior, acoustic; frozen at `f79d70f`) have been scored on
every set below.

- **The R1 line.** Params pooled top-1 ≥ 0.45 holds, 0.40–0.45 is weakened, and below 0.40 the claim is
  retracted.
- **Called bytes.** These are params' byte calls at the registered T(bytes, 0.995). The verdict follows the R2
  line.

| set | what it is | params top-1 | R1 / decision line | params called bytes @T995 |
|---|---|---|---|---|
| DEV common subset | 200 untouched DEV groups | 0.647 | (development) | 258/259 |
| live (stage S) | out-of-time live set, 455 groups | 0.551 | (stage S) | 459/461 |
| pro-M-A | prospective, session M, class A, 1,555 groups | 0.468 | holds (point estimate) | 1,288/1,291 holds |
| pro-M-B | prospective, session M, class B, 262 groups | 0.530 | ≥ 0.45 | 283/284 holds |
| s28-new | sealed release-sample set, 163 labelled groups | 0.292 | retracted | 39/39 not evaluable |
| TEST | sealed TEST, one run under amendment 1, 1,803 groups | 0.426 | weakened | 1,228/1,229 holds |
| pro-E-A | prospective, session E, class A, 492 groups | 0.456 | holds by 0.006 | 351/352 holds |
| pro-E-B | prospective, session E, class B, 540 groups | 0.484 | ≥ 0.45 | 431/433 holds |

**Sources.**
[method-panel live results](../examples/nov28/blind-mask-benchmark/method-panel/live-results.md) ·
[session M](../examples/nov28/prospective-acquisition/score-M/results.md) ·
[s28-new](../examples/nov28/release-sample-set/score/results.md) ·
[sealed TEST](../examples/nov28/blind-mask-benchmark/test-results.md) ·
[session E](../examples/nov28/prospective-acquisition/score-E/results.md)

## What the sets show

- **Byte calls are the stable property.** On their own complete, CRC-valid ciphertext, params' byte calls at
  T995 were wrong at most 3 times per set.
  - On another group's ciphertext the methods still call bytes, and nearly all of those calls are wrong.
  - Calls are only meaningful on a group's own ciphertext.
- **Top-1 tracks the mode class.**
  - On groups whose role-1 frames mostly use mode bytes 0x50–0x5F (the pre-declared `0x5x` stratum), params
    scores about 0.20–0.23 on every set.
  - Elsewhere it scores between 0.454 and 0.725.
  - The pooled score depends on how many `0x5x` groups a set contains, and on drift outside that class.
- **Intervals are wider than the group bootstrap suggests.** Sets are dominated by one capture or one broadcast.
  - On TEST, resampling captures puts 37% of draws below 0.40 and 44% at or above 0.45.
  - On pro-E-A, 45% of 100-counter block resamples fall below 0.45.
  - Treat R1 verdicts near 0.45 as close calls.
- **The other methods.** Learned-disc and rule-prior reach about 0.14–0.16 top-1 on every held-out set. Their called bits hold, but they
  make few byte calls. Acoustic predicts only subsamples, and its byte cutoff is not calibrated.

## State of the sealed material

- **TEST (`test.T1`).** Opened once, by the registered driver run of 2026-11-29. Under amendment 1, a changed
  method is a new method and may not use this TEST run.
- **Syn-test and transfer.** Still sealed. Their files are protected by the conventions in
  [the protocol](../examples/nov28/blind-mask-benchmark/protocol.md) and
  [amendment 1](../examples/nov28/blind-mask-benchmark/amendment-1.md).
  - *Note added later on November 30.* The registered C key sweep
    ([protocol](../examples/nov30/key-sweep/protocol.md)) read keys, counters and text, never audio, from the
    transfer split's March dumps and from the TEST captures. A hit would have ended their use as held-out sets.
    There was no hit in any family, including the seed scan that finished on 2026-12-01, and no mask method
    has read them.
- **Opened sets.** s28-new, pro-M-A/B and pro-E-A/B have been scored, so their truth has been opened. Use them
  for development, not as held-out tests.
- **New held-out data.** It needs a new prospective recording, labelled and sealed by the registered procedure
  in
  [the prospective-acquisition README](../examples/nov28/prospective-acquisition/README.md), before any method
  reads it.

## Hash pin changed by the main merge

`scripts/evs_evidence.py` changed on `main`. The change is additive: an opt-in `version=2` path, with the default
`version=1` behaviour unchanged. The file sits in the registered `evaluator_decoders_and_imports` hash set
(`work/catchup/next/registration.json`), and `scripts/mask_method_rule_prior.py` imports it.

- Every completed scoring run above was hash-checked before the merge.
- After it, the registered hash checks (`check_hashes.py` in each scoring directory, and the sealed-test
  driver's preflight) report this file as changed.
- **To re-run a frozen method under the existing registrations,** use the registered blob from git history. It
  is the version before `f4baa45`: `git show f4baa45^:scripts/evs_evidence.py`, with SHA-256 starting
  `8107835a`.

## Next: whole-role mask recovery

The benchmark's T1 task scores the five role-1 mask bytes (key bytes 11–15) of each group. The follow-up is to
recover a whole role's mask per group. Useful starting points:

- **Labels.** The fill crib at the ≥ 15/16 gate (class A) and guarded carousel recovery (class B) give full
  16-byte keys. Both are registered label sources with verifier scripts beside each label build (`work/acquire/`,
  untracked).
- **The hard case.** It is the `0x5x` mode class. The strata tables on every results page give per-method numbers
  there.
- **What a new method needs.** A registration and freeze before it sees any held-out data. A new prospective
  recording then supplies that held-out data, since TEST is spent.
