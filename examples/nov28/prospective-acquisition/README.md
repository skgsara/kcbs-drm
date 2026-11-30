# Prospective IQ acquisition, November 28–29 UTC (registered before recording)

This file was committed before any recording it describes began. Its commit time
is the registration time. The four mask-byte methods in
[`../blind-mask-benchmark/method-panel/`](../blind-mask-benchmark/method-panel/)
were frozen at `f79d70f`, before any of these recordings existed. Any groups
labelled from these recordings are therefore a prospective, out-of-time test
set for those methods.

## Receivers

Only two public UberSDR receivers within 3,000 km of Pyongyang offer `iq48`
(checked against the UberSDR instance directory on 2026-11-28 17:20 UTC):

| name | origin | session limit |
|---|---|---|
| `jl1edu` (Yokohama) | `https://ubersdr.jl1edu.freeddns.org` | none reported |
| `7l4iou` (Edogawa) | `https://7l4iou.tunnel.ubersdr.org` | 3,600 s |

## Schedule

KCBS-2's reported operating hours are 05:00–23:00 KST (20:00–14:00 UTC).

| session | UTC window | carriers probed | purpose |
|---|---|---|---|
| M (KST morning) | 2026-11-28 19:58 → 2026-11-29 00:00 | 3205 kHz; 6140 kHz | keyed groups for a prospective label set; two-station coverage |
| E (KST evening) | 2026-11-29 12:10 → 13:20 | 6140 kHz only | common-clock 6100 kHz AM plus 6140 kHz DRM reference window |

A 6140 kHz recording is always tuned to **6122 kHz**. This places the DRM
channel at +18 kHz and the 6100 kHz AM carrier at −22 kHz, both sampled by the
same clock.

## Fixed procedure

[`acquire.py`](acquire.py) runs both sessions unattended:

1. **Probe.** Each receiver records 12 s on each probed carrier. The DRM gate is
   the mean in-channel power (|f| < 4.5 kHz) minus the mean adjacent power
   (5.5–9.5 kHz away), at least **3 dB**.
   - Positive control: archived Edogawa 6140 kHz DRM measures 18.8 and 15.5 dB.
   - Negative control: overnight noise measured −0.5 to 1.2 dB at 17:22 UTC.
2. **Assign.** Each receiver goes to its carrier with the largest excess that
   passes the gate. If neither passes, the receiver is probed again every 5 min
   until the session ends.
3. **Record.** Once assigned, a receiver records back-to-back `iq48` segments of
   3,600 s (Yokohama) or 3,500 s (Edogawa) until the window closes.
   - Each segment uses `scripts/record_ubersdr_iq.py` with packet timing.
   - Reconnection gaps are left as gaps; they are never filled.
4. **Store.** Each WAV is converted to 16-bit stereo FLAC. The WAV is deleted
   only after the FLAC decodes to the recorder's `iq_pcm_sha256`. Every probe,
   assignment and segment is appended to `log.jsonl`.

## Use of the recordings

- **Demodulation.** IQ goes through the repository's Dream pipeline and then
  `scripts/salvage_msc_packets.py`. Only CRC-valid data units are used, with no
  single-bit repairs.
- **Keys.** Keys come from the text fill crib at the **≥15/16** gate. On DEV
  this gate agreed with CRC-supported keys in 318/318 and 174/174 groups.
- **Sealing.** Labels are built in the `dev.T1` layout and sealed by SHA-256
  before any mask method reads them.
- **Methods and thresholds.**
  - The methods scored are the frozen scripts and models whose hashes appear in
    the method-panel freezes.
  - Inclusion follows the DEV-only common-subset comparison.
  - Thresholds come from the stage-0 registration (`work/catchup/next/registration.json`).
    Its SHA-256 will be committed before the first prospective group is labelled.
- **Reporting.**
  - Results are reported per receiver and per carrier, with a wrong-group
    control and group-bootstrap intervals.
  - Counters already present in any benchmark split or contributed key file are
    excluded and counted.

The 13:00-style null outcome is possible: zero CRC-valid groups at a receiver
or carrier will be reported as such.

## Amendment registered 2026-11-28 ~19:40 UTC, before session M began

A second label class is added. It is reported separately and never merged
with the fill-crib class.

- **Class B, carousel-recovered.** The tool is
  `scripts/recover_carousel_keys.py` exactly as committed at `996bbe4`, run
  with default settings: strict two-displacement linking, the
  ambiguous-source filter, mandatory P±1..3 controls and the default phrase
  corpus. It is seeded only from this acquisition's own class-A (fill-crib)
  keys.
- **Run timing.** The tool runs once per receiver and carrier, after salvage,
  and its `keys.npz` content hash is committed before any method reads the
  set.
- **Excluded groups.**
  - Any group whose class-B key disagrees with its class-A key is excluded
    from both classes and counted.
  - If a capture's controls link at a wrong period, that capture's class-B
    keys are discarded.
- **What each class labels.**
  - Role 0 is checked with the EVS decoder-flag gate.
  - The check cannot see ks[11..15]. Class-B T1 labels therefore rest on
    record CRC and recurrence, or on two-displacement agreement.

On DEV, leave-one-capture-out runs of this tool agreed with the frozen labels
in 623/623 and 365/365 overlapping groups, with no wrong key.

## Acquisition notes (appended during session M; the procedure above is unchanged)

- **20:10–20:27 UTC, stale decoder state.** Recordings that reconnected inside
  one process reused the stream decoder, which holds state for a single
  connection. Those fragments decoded to garbage. All 19 are flagged
  `decoder_state_reused` and excluded. The 7 that had reached the data branch
  were withdrawn in `eda100d`. Since `678e9b1`, every segment gets a fresh
  decoder.
- **Reconnects.** Both servers close the stream every 4–35 min. Each close
  leaves a gap of about 10 s, recorded in `log.jsonl`. Gaps are never filled.
- **21:37 UTC decodability check.** Short finished windows were run through
  Dream and `salvage_msc_packets.py`. This check is not the registered label
  build, and no mask method read its output.

  | window | CRC-valid data units | complete groups |
  |---|---:|---:|
  | Edogawa 6140, 239 s | 552 | 182 |
  | Edogawa 3205, 348 s | 431 | 117 |
  | Yokohama 3205, 240 s | 1 | 0 |
  | Yokohama 3205, 300 s | 24 | 4 |

  Yokohama 3205 passed the probe gate at 18 dB but barely decodes. Its 6140
  probe was 2.0 dB, below the gate. The registered assignment is kept. Nearly
  all prospective groups from session M are expected to come from Edogawa.

## Session-M label build: deviations registered 2026-11-29 ~00:55 UTC, before class B ran and before any method read either class

- **Class A is sealed and its hashes are committed.** The manifest is
  [`seal-M/classA-seal.json`](seal-M/classA-seal.json).
  - 5,976 complete groups, 1,555 labelled at the ≥15/16 fill gate, 7,775 T1
    items. 0 counters were excluded and 0 conflicted.
  - K5 passed: 0 decoder flags on 23,325 role-0 frames. The wrong-key control
    flagged 29.2%.
  - Two independent verifiers re-derived every label. One used its own parser
    on the raw dumps; the other re-derived counts, exclusions and hashes. Both
    returned SEAL_WITH_NOTES.
  - **No method may read `pro-M-A` until class B has run and its exclusions are
    applied.**
- **Demodulation windows.** `demod_iq_window.py` accepts at most 600 s.
  Segments longer than that were demodulated in 600 s windows with 60 s overlap.
  The extraction, Dream binary and settings are otherwise unchanged. A counter
  is kept only where overlapping copies are byte-identical.
- **Class B invocation.** The registered tool, unchanged since `996bbe4`, guards
  its inputs against `*/work/acquire/*`, so all three default runs were refused
  before reading anything.
  - Class B is run with the single extra flag `--allow-sealed-input`.
  - For these inputs the flag only lifts the path guard. The sealed-counter
    check also passes without it: session-M counters 43,967,982–43,980,017 lie
    outside 43,730,000–43,772,000. The capture-id split check is unused.
  - All algorithm settings stay at their defaults: link rule, ambiguous-source
    filter, P±1..3 controls, phrase corpus and its exclusions.
- **Per-receiver reporting** uses the groups each stream decoded itself before
  cross-stream de-duplication:

  | stream | admitted groups |
  |---|---:|
  | Edogawa 3205 | 68 |
  | Yokohama 3205 | 317 |
  | Edogawa 6140 | 1,234 |

  Of these, 64 groups are admitted in two streams. The two copies are
  byte-identical, because 3205 and 6140 carry the same data units.

## Session-M class B sealed (2026-11-29 ~01:20 UTC, before any method read either class)

- **Seal.** The manifest is [`seal-M/classB-seal.json`](seal-M/classB-seal.json).
  It holds the content hashes of each run's `keys.npz`, recorded at run time,
  and of the sealed `pro-M-B` files.
- **Invocation.** Each receiver/carrier was run once. The tool equals `996bbe4`.
  The flags were defaults plus `--allow-sealed-input`, as registered above, plus
  `--workers 3`. `--workers` only sizes the optional EVS checker, which was not
  run, so it has no effect.

| stream | period | class-B keys |
|---|---|---|
| Yokohama 3205 | 897 confirmed: 146 recurring records, 0 at every P±1..3 control; XOR-link controls 0 in both rounds | 264 new: 186 phrase, 70 fill, 3 opening, 5 XOR-link |
| Edogawa 6140 | not confirmed: 601 had 541 recurring records, but P−3 had 381 (needs >2×); 897, 1202 and 1803 also recur | 0 |
| Edogawa 3205 | not confirmed: only 37 records in 626 s | 0 |

  The Edogawa 6140 pattern suggests the carousel period changed during the
  3.5 h stream. As registered, the run was not repeated.
- **Class A vs class B.** 4 class-B keys fall on groups class A labelled. All 4
  agree on all 16 bytes. Nothing was excluded and class A is unchanged.
- **Sealed set `pro-M-B`.**
  - 2,530 groups, 262 labelled, 1,310 T1 items. 258 of the labelled groups are
    labelled only by class B; class A had them below its gate (256) or
    ambiguous (2).
  - K5 passed: 0 flags on 3,930 role-0 frames, with a wrong-key control of
    32.6%.
  - An independent re-derivation found ks[11..15] inside the CRC span of a
    recurring multi-group record in 246 of the 258 class-B-only groups. The
    other 12 rest on zero padding, the mandatory fill block, or two-displacement
    agreement; they are reported by provenance.
- **Scoring rules.**
  - Classes A and B are scored and reported separately and never pooled; 4
    groups are targets in both.
  - Per-receiver results use each group's own streams, not its capture name. 11
    class-B groups sit in Edogawa-6140-named captures although their keys came
    from the Yokohama run.
  - Methods receive only the `*.inputs.npz` files.

## Session-M scoring results (2026-11-29)

- **Run.** The registered plan ([`score-M/run_plan.json`](score-M/run_plan.json),
  committed in `6501803` before any method run) was followed: all 38
  registered jobs ran from 01:31:58Z to 06:12:05Z, and truth was first read at
  06:12:48Z. An
  adversarial review found that the *results stand, with corrections*. Full
  results: [`score-M/results.md`](score-M/results.md).
- **pro-M-A (class A, 1,555 groups).** Params top-1 is 0.468 [0.451, 0.485],
  so R1 holds on its point estimate (bar 0.45). With 100-counter blocks the
  interval is [0.418, 0.520], and 1,234 of the groups come from one Edogawa
  6140 capture.
- **Called bytes and bits.** Params holds on both sets: 1,288/1,291 (A) and
  283/284 (B) bytes at T995, bits 0.9974 and 0.9964. Learned-disc's byte claim
  (47/49) and acoustic's bit claim (34/35) are retracted on A under the
  registered wording. Neither is statistically distinguishable from its target.
- **pro-M-B (class B, 262 groups).** Params top-1 is 0.530 [0.489, 0.569]. The
  gain over A is composition: within capture and mode class the sets agree.
  There is no sign of class-B label errors.
- **Controls.** R4 flags one control: the pro-M-B acoustic wrong-key control,
  at 0.0667 on 60 items (4 hits in 12 groups; p = 0.018 against the ModePrior
  rate). The flag is rule-mechanical and cannot be separated from a
  key-independent channel at these counts. Every other control is at or below
  0.0158.

## Session-E label build: procedure registered 2026-11-29 21:31 UTC (commit `5565561`), before any session-E label is built

Session E was recorded for the common-clock check, but its 6140 kHz DRM channel is also prospective, out-of-time
data for the frozen methods. Its groups are labelled with the session-M procedure, changed only as listed here.
No session-E label, key or truth file exists yet, and no mask method has read any session-E data.

- **Recordings.** Five segments on 6122 kHz (DRM at +18 kHz) recorded 12:21–13:20 UTC:
  - Edogawa: 3,371 s and 122 s;
  - Yokohama: 2,396 s, 942 s and 143 s.

  The recorders were restarted at 12:20:42 after a container restart, so 12:10–12:21 was not recorded. No receipt
  carries a decoder-state flag. The FLACs are on the data branch `data-nov29-prospective-iq`.
- **Demodulation.** As in session M:
  - Segments of 600 s or less use `work/acquire/demod-E/one.sh` as a single window. This is session M's `one.sh`
    with only the paths changed.
  - Longer segments use `work/acquire/label-E/demod/one_windowed.sh`. This is session M's `one_windowed.sh` with
    only the paths changed: 600 s windows, 60 s overlap.
  - An earlier exploratory windowed pass in `demod-E/` (30 s overlap) is not used.
  - A (counter, phase) seen in two windows is kept only if both copies are byte-identical. Otherwise the counter
    is dropped as a conflict.
- **Class A.** `work/acquire/label-E/build_prospective_E.py` is session M's `build_prospective.py` with only these
  changes:
  - session-E paths;
  - session window 12:10–13:20 UTC on 2026-11-29;
  - split `pro-E-A` and capture ids `pro-E-<receiver>-<carrier>-sNN`.

  It also has one added exclusion source (j). That source excludes every counter in `pro-M-A`, `pro-M-B` and
  `s28-new`, read from the `counters` member of their sealed inputs.
  - Session-E counters are expected near 44,017,000–44,020,000 by the receipt clock. That is about 37,000 above
    the highest of these sets' counters (43,980,016), so no overlap is expected.
  - The check is explicit because the general search skips `work/acquire/`.

  Everything else is unchanged:
  - the fill-crib gate of at least 15/16 with the ambiguity drop;
  - conflict drop and per-stream completeness;
  - a group complete in both streams is kept once;
  - exclusion sources (a)–(i);
  - the K5 decoder-flag check with its wrong-key control;
  - the `dev.T1` layout.
- **Class B.** `scripts/recover_carousel_keys.py`, hash-checked against `996bbe4`.
  - It runs once per receiver/carrier stream (Edogawa 6140, Yokohama 6140), seeded only from session E's own
    class-A keys.
  - It runs with default settings plus `--allow-sealed-input`, the same deviation as session M.
  - Each `keys.npz` is hashed on exit.
  - A group whose class-B and class-A keys disagree is excluded from both classes.
  - A stream whose controls link at a wrong period has its class-B keys discarded.
  - The class-B set is `pro-E-B`.
- **Verification and seal.**
  - Before any method reads either class, two independent verifiers re-derive the labels, counts, exclusions and
    hashes, as in session M.
  - The seal manifests (`seal-E/classA-seal.json`, `seal-E/classB-seal.json`) are committed.
- **Scoring.** A scoring plan for `pro-E-A` and `pro-E-B` is committed before any method runs.
  - It reuses the frozen methods, the registered thresholds, and the score-M readings R1–R5 and their rules.
  - The two classes are scored separately, and never pooled with each other or with any other set.
  - Per-receiver results use each group's own streams.
- **Null outcome.** If either class has too few groups for a reading, that reading is reported as not evaluable.

## Session-E classes A and B sealed (2026-11-29 ~21:55 UTC, before any method read either class)

- **Seals.** [`seal-E/classA-seal.json`](seal-E/classA-seal.json) and
  [`seal-E/classB-seal.json`](seal-E/classB-seal.json) hold the file and content hashes of each sealed set, its keys
  and supporting files. The class-B seal also records the run `keys.npz` hashes taken at run time.
- **Demod timing (disclosed).** The registered 600 s / 60 s windowed demod started at 21:29:47, about 80 s before
  the registration commit (21:31:10).
  - Demod output carries no labels and is deterministic.
  - Each long segment's first window is byte-identical to the earlier exploratory pass, which starts at the same
    point.
  - The label build ran after the commit, at 21:33.
- **pro-E-A (class A).**
  - 1,874 complete groups from 16 dumps; one Yokohama window decoded nothing.
  - 492 groups are labelled at the ≥ 15/16 fill gate, giving 2,460 T1 items in 3 captures.
  - 0 counters conflict and 0 are excluded. Every exclusion source (a)–(j) has 0 hits.
  - 143 groups are complete in both streams. They are kept once, in the Edogawa stream.
  - Admitted before de-duplication: Edogawa 458, Yokohama 74 (34 assigned to it plus 40 shared).
  - K5 passed: 0 decoder flags on 7,380 role-0 frames, against 29.7% on the wrong-key control.
- **pro-E-B (class B).**
  - **Edogawa 6140.** Period 682 is confirmed: 273 recurring records, against 0 at every P±1..3 control. The run
    gave 540 new keys: 341 phrase, 148 fill, 39 XOR-link and 12 opening.
  - **Yokohama 6140.** The tool's period 4,685 passed the confirmation rule at its minimum. Its 4 records are two
    record pairs recurring across a carousel edit, not the carousel period: 4,685 = 1,957 + 4 × 682, matching
    Edogawa's recurrence distances on the same broadcast. The run gave 11 new keys (6 fill, 5 phrase):
    - 5 agree with Edogawa keys on all 16 bytes;
    - 6 are Yokohama-only.
  - **Discard rules.** No registered discard rule fired. There are no XOR-link control links, no A-vs-B
    disagreement and no seed contradiction.
  - **Set size.** 549 class-B keys label 540 complete groups, giving 2,700 T1 items. 4 of these groups are also
    labelled in class A, and all 4 agree. 536 are class-B only.
  - K5 passed: 0 flags on 8,100 role-0 frames, against 29.4% on the control.
- **Build note.** The first class-B build crashed while writing its report: a session-M script name was left in the
  report code. Its outputs were deleted before anything read them. The rebuild produced byte-identical files. See
  `work/acquire/label-E/B/attempt1-partial/NOTE.txt`, which is sealed.
- **Verification.** Five independent verifiers, three for class A and two for class B, all returned
  SEAL_WITH_NOTES, with no blocker.
  - **Class A re-derives exactly with an independent parser and gate.**
    - All 492 labels match.
    - The 768 shared (counter, phase) DUs in the 60 s window overlaps are byte-identical.
    - None of the exploratory 30 s-overlap dumps was used.
  - **Amendment-1 section 10.3 text-repeat check on class A.**
    - 455 of the 492 groups are confirmed, 19 have no informative block and 18 are unconfirmed.
    - Wrong-key nulls confirm 0 blocks.
    - One group (counter 44019563) rests on the gate alone; nothing contradicts it.
    - With one fixed period, the 10.3 "contradicted" rule mis-flags 7 groups on this hour, because the carousel
      changes during it. No audited-label readout is therefore registered for session E.
  - **Class B.** 495 of 540 labels have key bytes 11–15 inside the CRC span of a recurring multi-group record
    (session M: 246 of 258).
    - Of the rest, by the verifier's tally (corrected 2026-11-30; the first version of this line mixed
      categories and summed to 539): 1 rests on a non-recurring CRC span, 15 on zero padding or a record's
      mandatory fill block, 25 on two-displacement XOR agreement, and 4 on a block equal to a class-A-keyed copy.
    - The 5 labels resting only on the mandatory fill block that follows a recurring record are the weakest
      labels in the set.
    - A wrong-key null removes all of this evidence.
  - **Copied report text.** One sentence of the class-B report text, copied from session M, says every labelled
    group is complete in the stream of the run that keyed it. This holds for 538 of 540 groups.
- **Scoring rules.** Classes A and B are scored separately and never pooled.
  - Per-receiver results use each group's own streams. 8 Yokohama-run labels sit in the Edogawa-named capture, and
    2 Edogawa-run labels sit in Yokohama captures.
  - The three captures are one broadcast and are not independent samples. As in `pro-M-A`, `run_id` can span
    captures.
  - Methods receive only the `*.inputs.npz` files.

## Session-E scoring plan registered (2026-11-29 22:17 UTC, commit `5326b0d`, before any method run)

- **Plan.** [`score-E/run_plan.json`](score-E/run_plan.json), SHA-256 `6aa4cc4c…9268`, written from the sealed
  `*.inputs.npz` files only. It uses session M's scoring machinery, the frozen methods, the registered thresholds
  and readings R1–R5, and keeps pro-E-A and pro-E-B separate.
- **Deviations from session M.** Every deviation is listed in the plan:
  - the amendment-1 patched evaluator. Its method-facing API is identical to the registered one, and the scorer
    re-scores stage S's live set exactly (15 of 15 rows).
  - subsample sizes: acoustic 100 + 100 groups, wrong-group 250 + 250, wrong-key 25 + 25.
  - a counter-block bootstrap with 100-counter blocks, reported beside the group bootstrap. It is descriptive.
- **Review.** Two reviewers checked the plan and the ported scripts before this commit.
  - They found one blocker: the new bootstrap code was handed row indices instead of group ids, which would have
    crashed the scorer.
  - That blocker and every other review item were fixed, unit-tested and re-reviewed.

## Session-E scoring results (2026-11-30)

- **Run.** The registered plan ([`score-E/run_plan.json`](score-E/run_plan.json), committed in `5326b0d`) was
  followed.
  - All 38 jobs ran from 22:18:01Z to 00:26:39Z with rc=0, none skipped or retried.
  - Truth was first read at 00:27:01Z, after every prediction file was hashed.
  - Every hash check passed, with 0 mismatches.
  - Full results: [`score-E/results.md`](score-E/results.md).
- **Review.** Three reviewers checked the page, then a final check. One reviewer re-scored independently with its
  own scorer and reproduced every number.
- **pro-E-A (class A, 492 groups).** Params top-1 is 0.456 [0.426, 0.487], so R1 holds on its point estimate by
  0.006 (15 of 2,460 items).
  - The descriptive counter-block interval is [0.358, 0.548].
  - *Post hoc,* 45% of block resamples fall below 0.45, so holds and weakened cannot be separated.
- **pro-E-B (class B, 540 groups).** Params scores 0.484 [0.456, 0.512]; the counter-block interval is
  [0.388, 0.577]. It is the same hour as pro-E-A, not an independent confirmation.
- **Called bytes and bits.**
  - Params' called bytes hold on both sets: 351/352 and 431/433 at T995.
  - The called bits of params, learned-disc and rule-prior hold on both sets.
  - Every other byte line, and acoustic's bits, is not evaluable.
- **Controls and labels.** No control is flagged; the highest is wrong-key acoustic at 0.016. No wrong called
  byte points to a label error.
- **Mode class.** Params scores about 0.22 on `0x5x` groups, as on every set. The drop from live is mostly
  outside that class: standardised to the live mix, pro-E-A would score 0.472.
